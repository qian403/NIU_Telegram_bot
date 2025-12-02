"""
NIU Activity Crawler Module
爬取宜蘭大學活動資訊
"""
from DrissionPage import Chromium, ChromiumOptions
import json
import re
from datetime import datetime
from typing import List, Dict, Optional


def crawl_activities(headless: bool = True, ignore_status: bool = False, limit: int = None) -> Optional[List[Dict]]:
    """
    爬取活動資訊
    
    Args:
        headless: 是否使用無頭模式（預設為 True）
        ignore_status: 是否忽略狀態篩選（預設為 False，若為 False 則只抓取報名中的活動）
        limit: 限制抓取的活動數量（預設為 None，抓取所有符合條件的）
    
    Returns:
        活動列表，如果失敗則回傳 None
    """
    # 設定 Chromium 選項
    co = ChromiumOptions()
    
    if headless:
        co.headless(True)
    
    # 自動分配連接埠，避免衝突
    co.auto_port()
    
    # 設定 user-agent 模擬真實瀏覽器
    co.set_user_agent(
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/120.0.0.0 Safari/537.36'
    )
    
    co.set_argument('--disable-dev-shm-usage')
    co.set_argument('--disable-gpu')
    
    # 建立瀏覽器實例
    browser = Chromium(addr_or_opts=co)
    tab = browser.latest_tab
    
    url = "https://ccsys.niu.edu.tw/MvcTeam/Act"
    
    try:
        print(f"正在開啟網站: {url}")
        tab.get(url)
        
        # 等待頁面載入
        print("等待頁面載入...")
        tab.wait(3)
        
        # 滾動到頁面底部以確保所有內容都載入
        print("滾動頁面以載入所有活動...")
        tab.scroll.to_bottom()
        tab.wait(2)
        
        # 尋找所有活動標題 (h3 標籤)
        print("正在抓取活動資訊...")
        activity_h3s = tab.eles("tag:h3")
        print(f"找到 {len(activity_h3s)} 個活動標題")
        
        activities = []
        active_count = 0
        ended_count = 0
        seen_activities = set()  # 用於去重
        
        for h3 in activity_h3s:
            # 如果有設定限制且已達到，則停止
            if limit and len(activities) >= limit:
                break
                
            try:
                # 獲取活動標題
                title = h3.text.strip()
                if not title:
                    continue
                
                # 獲取包含活動資訊的父元素
                parent = h3.parent()
                if not parent:
                    continue
                    
                parent_text = parent.text.strip()
                
                # 檢查狀態
                is_ended = "活動已結束" in parent_text
                is_active = "報名中" in parent_text
                
                # 判斷狀態文字
                status_text = "報名中" if is_active else ("已結束" if is_ended else "未知")

                if is_ended:
                    ended_count += 1
                    # 如果不忽略狀態且活動已結束，則跳過
                    if not ignore_status:
                        continue
                
                elif is_active:
                    active_count += 1
                    # 報名中的活動，繼續處理
                    pass
                    
                elif not ignore_status:
                    # 如果不忽略狀態，且不是報名中也不是已結束（可能是其他狀態），跳過
                    continue
                
                # 使用正則表達式提取活動編號
                activity_num_match = re.search(r'活動編號[：:]\s*(\d+)', parent_text)
                activity_num = activity_num_match.group(1) if activity_num_match else "未知"
                
                # 如果沒有活動編號，跳過
                if activity_num == "未知":
                    print(f"跳過無編號活動: {title}")
                    continue
                
                # 建立唯一識別來去重
                activity_id = f"{activity_num}_{title}"
                if activity_id in seen_activities:
                    continue
                seen_activities.add(activity_id)
                
                # 嘗試提取多元認證種類
                # 通常在狀態後面，例如 "報名中 多元成長 (已認證)" 或 "報名中多元成長 (已認證)"
                cert_type = "無"
                if "(已認證)" in parent_text:
                    # 先取得 (已認證) 前面的所有文字
                    raw_text = parent_text.split("(已認證)")[0].strip()
                    
                    # 移除所有可能的狀態前綴
                    # 注意順序：長詞優先移除，避免誤刪
                    status_prefixes = ["活動已結束", "報名中", "已額滿", "已結束"]
                    
                    cleaned_text = raw_text
                    for prefix in status_prefixes:
                        if cleaned_text.startswith(prefix):
                            cleaned_text = cleaned_text[len(prefix):].strip()
                    
                    # 如果清理後還有文字，取最後一個詞（以防中間還有其他雜訊）
                    # 但通常清理後剩下的就是認證種類了
                    if cleaned_text:
                        # 再次確認是否還有殘留的狀態詞（有時候會有重複）
                        for prefix in status_prefixes:
                            if cleaned_text.startswith(prefix):
                                cleaned_text = cleaned_text[len(prefix):].strip()
                        
                        cert_type = cleaned_text.split()[-1] if cleaned_text else "無"
                
                # 建立活動資訊
                activity_info = {
                    "活動編號": activity_num,
                    "活動名稱": title,
                    "狀態": status_text,
                    "多元認證種類": cert_type,
                    "抓取時間": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
                
                # 嘗試提取活動時間
                # 舊格式：活動時間：...
                # 新格式：直接顯示日期，如 2025/11/26 下午 12:00:00 ~ ...
                time_text = "未知時間"
                
                # 1. 嘗試找有「活動時間」標籤的
                time_match = re.search(r'活動時間[：:]\s*(.+?)(?:\n|$)', parent_text)
                if time_match:
                    time_text = time_match.group(1).strip()
                else:
                    # 2. 嘗試找日期格式 (YYYY/MM/DD)
                    date_match = re.search(r'(\d{4}/\d{1,2}/\d{1,2}.+?)(?:\n|$)', parent_text)
                    if date_match:
                        time_text = date_match.group(1).strip()
                
                if time_text != "未知時間":
                    activity_info["活動時間"] = time_text
                
                # 嘗試提取活動地點
                # 舊格式：活動地點：...
                # 新格式：通常在時間的下一行，或者沒有標籤
                location_text = "未知地點"
                
                location_match = re.search(r'活動地點[：:]\s*(.+?)(?:\n|$)', parent_text)
                if location_match:
                    location_text = location_match.group(1).strip()
                elif time_text != "未知時間":
                    # 嘗試找時間後面的那一行
                    # 先把 text 依換行分割
                    lines = parent_text.split('\n')
                    for i, line in enumerate(lines):
                        if time_text in line and i + 1 < len(lines):
                            next_line = lines[i+1].strip()
                            if next_line and not any(x in next_line for x in ['本校', '教職員', '學生', '報名']):
                                location_text = next_line
                                break
                                
                if location_text != "未知地點":
                    activity_info["活動地點"] = location_text
                
                # 嘗試提取報名時間
                registration_match = re.search(r'報名時間[：:]\s*(.+?)(?:\n活動地點|活動時間|報名人數|$)', parent_text, re.DOTALL)
                if registration_match:
                    reg_text = registration_match.group(1).strip()
                    reg_text = ' '.join(reg_text.split())
                    if reg_text and len(reg_text) > 5 and not any(x in reg_text for x in ['活動地點', '活動時間', '活動編號']):
                        activity_info["報名時間"] = reg_text
                
                activities.append(activity_info)
                # print(f"✓ [{activity_num}] {title} ({status_text})")  # 移除輸出
                
            except Exception as e:
                # 靜默處理錯誤 -> 改為印出錯誤以便除錯
                print(f"處理活動時發生錯誤: {e}")
                continue
        
        print(f"\n統計結果:")
        print(f"- 報名中: {active_count} 個活動")
        print(f"- 已結束: {ended_count} 個活動")
        print(f"- 總計抓取: {len(activities)} 個活動")
        
        return activities
        
    except Exception as e:
        print(f"爬取失敗: {e}")
        return None
        
    finally:
        # 關閉瀏覽器
        print("\\n正在關閉瀏覽器...")
        print("\n正在關閉瀏覽器...")
        browser.quit()
        print("已關閉瀏覽器。")


def format_activity_message(activity: Dict) -> str:
    """
    將活動資訊格式化為 Telegram 訊息
    格式：
    名稱
    編號
    時間日期
    地點
    多元認證種類
    """
    name = activity.get('活動名稱', '未知活動')
    num = activity.get('活動編號', '未知')
    time_str = activity.get('活動時間', '未知時間')
    location = activity.get('活動地點', '未知地點')
    cert_type = activity.get('多元認證種類', '無')
    
    # 移除 HTML 標籤（如果有）並進行轉義
    name = name.replace('<', '&lt;').replace('>', '&gt;')
    location = location.replace('<', '&lt;').replace('>', '&gt;')
    
    # 建立活動連結
    url = f"https://ccsys.niu.edu.tw/MvcTeam/Act/Apply/{num}"
    
    message = (
        f"<a href='{url}'><b>{name}</b></a>\n"
        f"{num}\n"
        f"{time_str}\n"
        f"{location}\n"
        f"{cert_type}"
    )
    
    return message


if __name__ == "__main__":
    # 測試爬蟲功能
    activities = crawl_activities(headless=False)
    
    if activities:
        # 儲存為 JSON 檔案
        output_file = "data/activities.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(activities, f, ensure_ascii=False, indent=2)
        
        print(f"\\n✅ 已將 {len(activities)} 個報名中的活動儲存到 {output_file}")
        
        print("\\n" + "="*50)
        print("報名中的活動列表:")
        print("="*50)
        for activity in activities:
            print("\\n" + format_activity_message(activity))
            print("-" * 50)
