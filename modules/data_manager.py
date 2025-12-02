"""
Data Manager Module
管理已發送活動記錄
"""
import json
import os
from typing import Set, Dict
from datetime import datetime

# 資料檔案路徑
DATA_DIR = "data"
SENT_ACTIVITIES_FILE = os.path.join(DATA_DIR, "sent_activities.json")

# 全域快取變數
_activities_cache: Dict[str, Dict] = None


def ensure_data_dir():
    """確保資料目錄存在"""
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)


def load_sent_activities(force_reload: bool = False) -> Dict[str, Dict]:
    """
    載入已發送活動記錄
    
    Args:
        force_reload: 是否強制重新讀取檔案
    
    Returns:
        已發送活動的字典，key 為活動編號，value 為活動詳細資訊
    """
    global _activities_cache
    
    # 如果快取存在且不強制重讀，直接返回快取
    if _activities_cache is not None and not force_reload:
        return _activities_cache
        
    ensure_data_dir()
    
    if not os.path.exists(SENT_ACTIVITIES_FILE):
        _activities_cache = {}
        return _activities_cache
    
    try:
        with open(SENT_ACTIVITIES_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
            # 兼容舊格式：如果是舊的 ID 列表格式，轉換為新格式
            if "activity_ids" in data:
                print("檢測到舊格式資料，進行遷移...")
                _activities_cache = {aid: {"id": aid, "migrated": True} for aid in data["activity_ids"]}
            else:
                _activities_cache = data.get("activities", {})
                
            return _activities_cache
    except Exception as e:
        print(f"載入已發送活動記錄失敗: {e}")
        _activities_cache = {}
        return _activities_cache


def save_sent_activities(activities: Dict[str, Dict]) -> bool:
    """
    儲存已發送活動記錄
    
    Args:
        activities: 活動字典
    
    Returns:
        是否成功儲存
    """
    global _activities_cache
    ensure_data_dir()
    
    try:
        # 更新快取
        _activities_cache = activities
        
        with open(SENT_ACTIVITIES_FILE, 'w', encoding='utf-8') as f:
            json.dump({"activities": activities}, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f"儲存已發送活動記錄失敗: {e}")
        return False


def is_activity_sent(activity_id: str) -> bool:
    """
    檢查活動是否已發送
    
    Args:
        activity_id: 活動編號
    
    Returns:
        是否已發送
    """
    sent_activities = load_sent_activities()
    return activity_id in sent_activities


def mark_activity_sent(activity: Dict) -> bool:
    """
    標記活動為已發送
    
    Args:
        activity: 活動詳細資訊字典 (必須包含 '活動編號')
    
    Returns:
        是否成功標記
    """
    activity_id = activity.get('活動編號')
    if not activity_id:
        print("無法標記活動：缺少活動編號")
        return False
        
    sent_activities = load_sent_activities()
    
    # 添加發送時間
    activity_record = activity.copy()
    activity_record['sent_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    sent_activities[activity_id] = activity_record
    return save_sent_activities(sent_activities)


def get_sent_count() -> int:
    """
    獲取已發送活動數量
    
    Returns:
        已發送活動數量
    """
    return len(load_sent_activities())
