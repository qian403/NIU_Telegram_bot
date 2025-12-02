import os
import time
import logging
from DrissionPage import ChromiumPage, ChromiumOptions
from .user_manager import get_user_credentials

logger = logging.getLogger(__name__)

def get_browser():
    """取得瀏覽器實例"""
    co = ChromiumOptions()
    co.set_argument('--headless')  # 無頭模式
    co.set_argument('--disable-gpu')
    co.set_argument('--disable-dev-shm-usage')
    
    # 自動分配連接埠，避免衝突 (這是解決 Handshake 404 的關鍵)
    co.auto_port()
    
    # 設定 User Agent
    co.set_user_agent('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
    
    # 設定視窗大小 (避免 RWD 導致元素隱藏)
    co.set_argument('--window-size=1920,1080')
    
    # 啟用無痕模式 (Incognito)，確保資料隔離，不會有帳號殘留問題
    co.incognito()
    
    # 自動分配連接埠，避免衝突 (這是解決 Handshake 404 的關鍵)
    co.auto_port()
    
    # 設定 User Agent
    co.set_user_agent('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
    
    # 嘗試建立瀏覽器，如果失敗則重試
    try:
        return ChromiumPage(addr_or_opts=co)
    except Exception as e:
        logger.warning(f"瀏覽器初始化失敗，嘗試重試: {e}")
        time.sleep(1)
        return ChromiumPage(addr_or_opts=co)

def register_activity(user_id: int, activity_id: str) -> tuple[bool, str]:
    """
    執行一鍵報名
    
    Args:
        user_id: Telegram User ID
        activity_id: 活動編號
        
    Returns:
        (是否成功, 訊息)
    """
    # 1. 取得使用者憑證
    credentials = get_user_credentials(user_id)
    if not credentials:
        return False, "尚未設定帳號密碼，請先至「登入設定」進行綁定。"
        
    student_id, password = credentials
    
    page = None
    try:
        # 2. 初始化瀏覽器
        page = get_browser()
        
        # 3. 前往活動頁面 (會自動導向登入頁)
        target_url = f"https://ccsys.niu.edu.tw/MvcTeam/Act/Apply/{activity_id}"
        # logger.info(f"正在前往活動頁面: {target_url}")
        page.get(target_url)
        
        # 4. 檢查是否需要登入
        if page.ele('#loginLink'):
            # logger.info("檢測到登入按鈕，點擊前往登入頁面...")
            page.ele('#loginLink').click(by_js=True)
            page.wait.load_start()
            
        if page.ele('#Account') and page.ele('#Password'):
            # logger.info("檢測到登入頁面，嘗試自動登入...")
            
            # 輸入帳號密碼
            page.ele('#Account').input(student_id)
            page.ele('#Password').input(password)
            
            # 等待一下，確保輸入完成
            time.sleep(0.2)
            
            # 點擊登入
            # 優先使用 XPath，因為它最精確
            login_btn = page.ele('xpath://input[@type="submit" and @value="登入"]') or \
                        page.ele('xpath://input[@type="submit"]') or \
                        page.ele('.btn-primary') or \
                        page.ele('tag:input@value=登入')
            
            # 如果還是找不到，嘗試先找 form 再找按鈕
            if not login_btn:
                form = page.ele('tag:form')
                if form:
                    login_btn = form.ele('tag:input@type=submit')
                        
            if login_btn:
                # logger.info(f"找到登入按鈕...嘗試點擊...")
                login_btn.click(by_js=True)
            else:
                logger.error("找不到登入按鈕")
                return False, "找不到登入按鈕，網頁結構可能已變更。"
            
            # 等待登入完成與跳轉
            page.wait.load_start()
            
            # 檢查是否登入失敗
            if "登入失敗" in page.html or "密碼錯誤" in page.html:
                return False, "登入失敗，請檢查您的學號與密碼是否正確。"
                
            # 登入成功後，再次前往活動報名頁面
            page.get(target_url)
            # page.wait.load_start() # 移除這行，直接找元素比較快
        
        # 5. 搜尋報名按鈕
        # logger.info("正在搜尋報名按鈕...")
        
        # 優先尋找確定的按鈕樣式
        # 設定較短的 timeout，避免卡住太久
        register_btn = page.ele('.btn.btn-lg.btn-primary', timeout=2)
        
        if not register_btn:
            register_keywords = ["我要報名", "報名", "Register", "Apply", "提交", "Submit"]
            for keyword in register_keywords:
                # 使用較短的 timeout
                register_btn = page.ele(f'tag:button@@text():{keyword}', timeout=1) or \
                               page.ele(f'tag:input@@type=submit@@value:{keyword}', timeout=1) or \
                               page.ele(f'text:{keyword}', timeout=1)
                if register_btn:
                    break
                
        if register_btn:
            # logger.info(f"找到報名按鈕: {register_btn.text}")
            register_btn.click(by_js=True)
            
            # 處理可能的確認對話框
            try:
                page.handle_alert(accept=True)
            except Exception:
                pass
                
            # 等待結果
            time.sleep(1)
            
            # 判斷是否報名成功
            if "報名成功" in page.html or "已報名" in page.html:
                return True, "🎉 報名成功！"
            else:
                return True, "已執行報名動作，請確認是否收到報名成功通知。"
        else:
            # 檢查是否已經報名過
            if "取消報名" in page.html:
                return False, "您已經報名過此活動囉！"
            if "報名額滿" in page.html:
                return False, "很遺憾，此活動已額滿。"
            if "報名截止" in page.html:
                return False, "此活動報名已截止。"
                
            return False, "找不到報名按鈕，請稍後再試。"
            
    except Exception as e:
        logger.error(f"一鍵報名發生錯誤: {e}")
        return False, f"發生未預期的錯誤: {str(e)}"
    finally:
        if page:
            page.quit()
