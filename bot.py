"""
NIU Telegram Bot - 多功能 Telegram 機器人
自動爬取並發布宜蘭大學活動到頻道
"""
import os
import logging
from datetime import time
from dotenv import load_dotenv
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    filters,
)
from telegram import (
    Update,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

# 匯入自訂模組
from modules.act_crawler import crawl_activities, format_activity_message
from modules.data_manager import is_activity_sent, mark_activity_sent, get_sent_count, load_sent_activities
from modules.user_manager import get_user_credentials
from modules.auth_handler import (
    login_start, login_confirm, login_relogin, login_delete,
    receive_student_id, receive_password, cancel_login,
    CONFIRM_DISCLAIMER, STUDENT_ID, PASSWORD
)
from modules.act_register import register_activity

# 載入環境變數
load_dotenv()

# 設定日誌
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# 設定
CHANNEL_ID = os.getenv('TELEGRAM_CHANNEL', '@niuccsys')


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 /start 指令"""
    user = update.effective_user
    
    # 建立主選單鍵盤 (Inline Keyboard)
    keyboard = [
        [InlineKeyboardButton("宜大活動", callback_data="show_menu")],
        [InlineKeyboardButton("登入設定", callback_data="login_settings")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_html(
        f"你好 {user.mention_html()}！\n\n"
        f"歡迎使用 NIU Telegram Bot！\n"
        f"點擊下方按鈕查看最新活動，或使用 /help 查看可用指令。",
        reply_markup=reply_markup
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 /help 指令"""
    help_text = """
📚 <b>可用指令</b>

/start - 開始使用機器人
/help - 顯示此幫助訊息
/stats - 查看統計資訊

🤖 <b>自動功能</b>
• 每天早上 9:00 自動爬取活動
• 自動發布新活動到頻道 {channel}
• 避免重複發送相同活動
    """.format(channel=CHANNEL_ID)
    await update.message.reply_html(help_text)


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """顯示統計資訊"""
    sent_count = get_sent_count()
    stats_text = f"""
📊 <b>統計資訊</b>

📝 已發送活動數: {sent_count}
📢 發布頻道: {CHANNEL_ID}
⏰ 爬取時間: 每天早上 9:00
    """
    await update.message.reply_html(stats_text)


async def get_activity_menu(page: int = 0, items_per_page: int = 5):
    """產生活動選單的內容與鍵盤"""
    # 載入所有活動
    all_activities = load_sent_activities()
    
    # 篩選報名中的活動
    active_activities = []
    for aid, activity in all_activities.items():
        if activity.get("狀態") == "報名中":
            active_activities.append(activity)
            
    # 排序：最新的在前面
    active_activities.sort(key=lambda x: x.get("活動編號", "0"), reverse=True)
    
    if not active_activities:
        return "目前沒有報名中的活動。", None
        
    # 計算總頁數
    total_pages = (len(active_activities) + items_per_page - 1) // items_per_page
    
    # 確保頁碼在有效範圍內
    if page < 0: page = 0
    if page >= total_pages: page = total_pages - 1
    
    # 取得當前頁面的活動
    start_idx = page * items_per_page
    end_idx = start_idx + items_per_page
    current_page_activities = active_activities[start_idx:end_idx]
    
    # 建立 Inline Buttons
    keyboard = []
    for activity in current_page_activities:
        title = activity.get("活動名稱", "未知活動")
        aid = activity.get("活動編號", "")
        # 截斷過長的標題
        if len(title) > 20:
            title = title[:20] + "..."
            
        # 修改：點擊進入詳情頁，傳遞 aid 和當前頁碼
        keyboard.append([InlineKeyboardButton(title, callback_data=f"view_activity_{aid}_{page}")])
    
    # 加入分頁按鈕
    pagination_buttons = []
    if page > 0:
        pagination_buttons.append(InlineKeyboardButton("⬅️ 上一頁", callback_data=f"page_{page-1}"))
    
    # 顯示頁碼
    pagination_buttons.append(InlineKeyboardButton(f"{page+1}/{total_pages}", callback_data="noop"))
    
    if page < total_pages - 1:
        pagination_buttons.append(InlineKeyboardButton("下一頁 ➡️", callback_data=f"page_{page+1}"))
        
    keyboard.append(pagination_buttons)
    
    # 加入回主選單按鈕
    keyboard.append([InlineKeyboardButton("🔙 回主選單", callback_data="back_to_main")])
        
    reply_markup = InlineKeyboardMarkup(keyboard)
    text = f"📋 <b>報名中的活動列表 ({len(active_activities)})</b>\n\n點擊活動名稱查看詳細資訊："
    
    return text, reply_markup

async def show_activity_details(update: Update, context: ContextTypes.DEFAULT_TYPE, aid: str, page: int) -> None:
    """顯示活動詳細資訊"""
    query = update.callback_query
    all_activities = load_sent_activities()
    activity = all_activities.get(aid)
    
    if not activity:
        await query.answer("找不到該活動資訊", show_alert=True)
        return

    # 取得活動資訊
    title = activity.get("活動名稱", "未知活動")
    time_info = activity.get("活動時間", "未知時間")
    
    # 檢查使用者是否已登入
    user_id = query.from_user.id
    has_credentials = get_user_credentials(user_id) is not None
    
    # 建立訊息內容
    text = (
        f"<b>{title}</b>\n\n"
        f"📅 時間：{time_info}\n"
        f"🔢 編號：{aid}\n\n"
    )
    
    if has_credentials:
        text += (
            f"ℹ️ <b>一鍵報名說明：</b>\n"
            f"點擊「⚡️ 一鍵報名」即可自動完成登入與報名，可能會需要等待約 5 - 10 秒 。\n"
        )
    else:
        text += (
            f"ℹ️ <b>提示：</b>\n"
            f"您尚未設定學校帳號，無法使用一鍵報名功能。\n"
            f"請至主選單的「登入設定」進行綁定。\n"
        )
    
    # 建立按鈕
    url = f"https://ccsys.niu.edu.tw/MvcTeam/Act/Apply/{aid}"
    keyboard = []
    
    # 只有已登入的使用者才顯示一鍵報名
    if has_credentials:
        keyboard.append([InlineKeyboardButton("⚡️ 一鍵報名", callback_data=f"register_{aid}")])
        
    keyboard.append([InlineKeyboardButton("🌐 前往頁面", url=url)])
    keyboard.append([InlineKeyboardButton("🔙 返回上一頁", callback_data=f"page_{page}")])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(text=text, reply_markup=reply_markup, parse_mode='HTML')


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理所有 Callback Query (按鈕點擊)"""
    query = update.callback_query
    await query.answer()
    
    data = query.data
    
    if data == "show_menu":
        # 顯示第一頁活動
        text, reply_markup = await get_activity_menu(page=0)
        await query.edit_message_text(text=text, reply_markup=reply_markup, parse_mode='HTML')
        return

    if data == "back_to_main":
        # 回到主選單
        keyboard = [
            [InlineKeyboardButton("宜大活動", callback_data="show_menu")],
            [InlineKeyboardButton("登入設定", callback_data="login_settings")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # 嘗試取得使用者名稱，如果沒有就用 "同學"
        user_name = query.from_user.first_name if query.from_user else "同學"
        
        await query.edit_message_text(
            text=f"你好 {user_name}！\n\n"
                 f"歡迎使用 NIU Telegram Bot！\n"
                 f"點擊下方按鈕查看最新活動，或使用 /help 查看可用指令。",
            reply_markup=reply_markup,
            parse_mode='HTML'
        )
        return

    if data == "noop":
        return



    if data.startswith("page_"):
        page = int(data.split("_")[1])
        text, reply_markup = await get_activity_menu(page=page)
        
        try:
            await query.edit_message_text(text=text, reply_markup=reply_markup, parse_mode='HTML')
        except Exception:
            pass
        return

    if data.startswith("view_activity_"):
        # data format: view_activity_{aid}_{page}
        parts = data.split("_")
        if len(parts) >= 4:
            aid = parts[2]
            page = int(parts[3])
            await show_activity_details(update, context, aid, page)
        return

    if data.startswith("register_"):
        activity_id = data.split("_")[1]
        
        # 顯示處理中提示
        await query.answer("正在嘗試一鍵報名，請稍候...", show_alert=False)
        
        # 執行報名 (這可能會花一點時間，建議用 run_in_executor 或 async 封裝，這裡先直接呼叫)
        # 注意：DrissionPage 是同步的，可能會阻塞 Event Loop，最好是放在 thread 裡跑
        # 但為了簡單起見，這裡先這樣寫，如果卡住再優化
        
        try:
            success, message = register_activity(query.from_user.id, activity_id)
            
            # 回報結果
            if success:
                await query.message.reply_text(f"✅ 活動 {activity_id}：\n{message}")
            else:
                await query.message.reply_text(f"❌ 活動 {activity_id} 報名失敗：\n{message}")
                
        except Exception as e:
            await query.message.reply_text(f"❌ 發生錯誤：{e}")
        return


async def check_and_post_activities(context: ContextTypes.DEFAULT_TYPE, limit: int = None, ignore_status: bool = False, force: bool = False) -> None:
    """
    檢查並發布新活動到頻道
    此函數被定時任務和手動指令呼叫
    
    Args:
        context: Telegram context
        limit: 限制發送的活動數量（None 表示不限制）
        ignore_status: 是否忽略狀態篩選（預設為 False）
        force: 是否強制發送（忽略已發送檢查，預設為 False）
    """
    logger.info("開始檢查新活動...")
    
    try:
        # 爬取活動
        # 如果是測試模式 (force=True)，則傳入 limit 給爬蟲，讓它只抓取前 N 個
        crawler_limit = limit if force else None
        activities = crawl_activities(headless=True, ignore_status=ignore_status, limit=crawler_limit)
        
        if not activities:
            logger.warning("未抓取到任何活動")
            return
        
        logger.info(f"抓取到 {len(activities)} 個活動")
        
        # 檢查並收集新活動
        new_activities = []
        
        for activity in activities:
            # 如果設定了限制且已達到數量，停止
            if limit is not None and len(new_activities) >= limit:
                break
                
            activity_id = activity['活動編號']
            
            # 檢查是否已發送 (除非強制發送)
            if not force and is_activity_sent(activity_id):
                continue
            
            new_activities.append(activity)
            # 標記為已發送
            mark_activity_sent(activity)
            
        if not new_activities:
            logger.info("沒有新活動需要發布")
            return

        logger.info(f"發現 {len(new_activities)} 個新活動，準備發送...")
        
        # 整合訊息發送
        # 由於 Telegram 訊息長度限制（4096 字符），如果活動太多可能需要分段
        # 但通常每天新活動不會太多，這裡先簡單處理，每 5 個活動發送一則訊息
        
        chunk_size = 5
        for i in range(0, len(new_activities), chunk_size):
            chunk = new_activities[i:i + chunk_size]
            
            messages = []
            for activity in chunk:
                messages.append(format_activity_message(activity))
            
            # 用分隔線連接多個活動
            full_message = "\n\n" + "-"*20 + "\n\n".join(messages)
            
            try:
                logger.info(f"嘗試發送整合訊息到頻道: {CHANNEL_ID}")
                await context.bot.send_message(
                    chat_id=CHANNEL_ID,
                    text=full_message,
                    parse_mode='HTML'
                )
                logger.info(f"✅ 已發送 {len(chunk)} 個活動的整合訊息")
            except Exception as e:
                logger.error(f"❌ 發送整合訊息失敗: {e}")
                
        logger.info(f"✨ 成功處理 {len(new_activities)} 個新活動")
            
    except Exception as e:
        logger.error(f"檢查活動時發生錯誤: {e}")
        logger.exception("完整錯誤堆疊:")





async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理錯誤"""
    logger.error(f"更新 {update} 造成錯誤 {context.error}")


def main() -> None:
    """主程式"""
    # 取得 Bot Token
    token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not token:
        logger.error("未設定 TELEGRAM_BOT_TOKEN 環境變數！")
        return

    # 建立 Application
    application = Application.builder().token(token).build()

    # 註冊指令處理器
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("stats", stats_command))
    
    # 註冊 ConversationHandler
    login_handler = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(login_start, pattern="^login_settings$"),
            CallbackQueryHandler(login_relogin, pattern="^relogin$"),
            CallbackQueryHandler(login_delete, pattern="^delete_login$")
        ],
        states={
            CONFIRM_DISCLAIMER: [
                CallbackQueryHandler(login_confirm, pattern="^agree_disclaimer$"),
                CallbackQueryHandler(login_confirm, pattern="^cancel_login$")
            ],
            STUDENT_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_student_id)],
            PASSWORD: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_password)],
        },
        fallbacks=[CommandHandler("cancel", cancel_login)],
    )
    application.add_handler(login_handler)

    # 註冊 CallbackQuery 處理器 (處理按鈕點擊)
    # 注意：這要放在 ConversationHandler 之後，以免攔截掉 entry_points
    application.add_handler(CallbackQueryHandler(handle_callback))
    
    # application.add_handler(CommandHandler("check_activities", check_activities_command))
    # application.add_handler(CommandHandler("test_latest", test_latest_command))

    # 註冊錯誤處理器
    application.add_error_handler(error_handler)

    # 設定定時任務：每天早上 9:00 執行
    job_queue = application.job_queue
    job_queue.run_daily(
        check_and_post_activities,
        time=time(hour=9, minute=0, second=0),  # 每天 9:00:00
        name="daily_activity_check"
    )
    logger.info("✅ 已設定定時任務：每天早上 9:00 檢查活動")
    
    # 啟動時執行初始化檢查
    job_queue.run_once(
        startup_check,
        when=5,  # 啟動後 5 秒執行
        name="startup_check"
    )
    logger.info("✅ 將在啟動後 5 秒執行初始化檢查")

    # 啟動 Bot
    logger.info("Bot 啟動中...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


async def startup_check(context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    啟動時的初始化檢查
    如果是第一次運行（沒有歷史記錄），則只記錄不發送
    如果有歷史記錄，則什麼都不做（等待定時任務觸發）
    """
    logger.info("執行啟動初始化檢查...")
    
    # 檢查是否有歷史記錄
    if get_sent_count() == 0:
        logger.info("檢測到首次運行（無歷史記錄），將爬取並記錄當前活動但不發送通知")
        try:
            # 爬取所有報名中的活動
            activities = crawl_activities(headless=True, ignore_status=False)
            
            if activities:
                count = 0
                for activity in activities:
                    activity_id = activity['活動編號']
                    if mark_activity_sent(activity):
                        count += 1
                logger.info(f"✅ 初始化完成：已記錄 {count} 個活動到資料庫")
            else:
                logger.info("初始化完成：目前沒有報名中的活動")
                
        except Exception as e:
            logger.error(f"初始化過程發生錯誤: {e}")
    else:
        logger.info("檢測到已有歷史記錄，跳過初始化，等待每日定時任務執行")


if __name__ == '__main__':
    main()

