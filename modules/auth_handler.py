import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler
from .user_manager import get_user_credentials, save_user_credentials, delete_user_credentials

# 設定日誌
logger = logging.getLogger(__name__)

# 定義對話狀態
CONFIRM_DISCLAIMER, STUDENT_ID, PASSWORD = range(3)

async def login_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """開始登入流程 - 顯示免責聲明"""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    credentials = get_user_credentials(user_id)
    
    if credentials:
        # 如果已經登入過，詢問是否要重新設定
        keyboard = [
            [InlineKeyboardButton("重新設定", callback_data="relogin")],
            [InlineKeyboardButton("刪除我的密碼資訊", callback_data="delete_login")],
            [InlineKeyboardButton("🔙 回主選單", callback_data="back_to_main")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.edit_message_text(
            f"您目前已設定學號：{credentials[0]}\n"
            f"請問要執行什麼操作？",
            reply_markup=reply_markup
        )
        return ConversationHandler.END
    
    # 顯示免責聲明
    disclaimer_text = (
        "⚠️ <b>重要聲明與授權</b>\n\n"
        "為了提供一鍵報名等等方便的功能，本服務需要儲存您的學校帳號與密碼。\n\n"
        "1. 您的密碼將經過<b>加密</b>儲存，僅用於此機器人，絕不做其他用途。\n"
        "2. <b>本機器人與宜蘭大學無任何官方合作或背書關係</b>，純屬個人開發之輔助工具。\n"
        "3. 您可以隨時刪除已儲存的資料。\n\n"
        "請確認您已了解上述風險並同意授權使用。"
    )
    
    keyboard = [
        [InlineKeyboardButton("✅ 我同意並繼續", callback_data="agree_disclaimer")],
        [InlineKeyboardButton("❌ 取消", callback_data="cancel_login")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(disclaimer_text, reply_markup=reply_markup, parse_mode='HTML')
    return CONFIRM_DISCLAIMER

async def login_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """使用者同意免責聲明"""
    query = update.callback_query
    await query.answer()
    
    if query.data == "cancel_login":
        await query.edit_message_text("已取消登入設定。")
        return ConversationHandler.END
        
    await query.edit_message_text("感謝您的信任。\n\n請輸入您的學號：")
    return STUDENT_ID

async def login_relogin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """重新登入（從按鈕觸發）"""
    query = update.callback_query
    await query.answer()
    
    # 重新登入也需要同意免責聲明嗎？通常重新設定表示已經同意過，但為了保險起見，
    # 這裡直接進入輸入學號，或者也可以跳轉到免責聲明。
    # 為了流程順暢，假設重新設定的使用者已知情。
    await query.edit_message_text("請輸入您的學號：")
    return STUDENT_ID

async def login_delete(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """刪除登入資料"""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    if delete_user_credentials(user_id):
        await query.edit_message_text("✅ 已刪除您的密碼資訊。")
    else:
        await query.edit_message_text("❌ 刪除失敗，請稍後再試。")
        
    # 延遲後回到主選單（這裡簡單處理，讓使用者自己點）
    keyboard = [[InlineKeyboardButton("🔙 回主選單", callback_data="back_to_main")]]
    await query.edit_message_reply_markup(InlineKeyboardMarkup(keyboard))
    return ConversationHandler.END

async def receive_student_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """接收學號"""
    student_id = update.message.text.strip()
    context.user_data['student_id'] = student_id
    
    await update.message.reply_text(
        f"收到學號：{student_id}\n"
        f"請接著輸入密碼（輸入後我會立刻刪除訊息以保安全）："
    )
    return PASSWORD

async def receive_password(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """接收密碼並儲存"""
    password = update.message.text.strip()
    user_id = update.effective_user.id
    student_id = context.user_data.get('student_id')
    
    # 立刻刪除使用者的密碼訊息
    try:
        await update.message.delete()
    except Exception as e:
        logger.error(f"刪除密碼訊息失敗: {e}")
    
    if save_user_credentials(user_id, student_id, password):
        await update.message.reply_text("✅ 登入資料設定成功！您的密碼已儲存。")
    else:
        await update.message.reply_text("❌ 設定失敗，請稍後再試。")
        
    # 清除暫存
    context.user_data.clear()
    return ConversationHandler.END

async def cancel_login(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """取消登入"""
    await update.message.reply_text("已取消登入設定。")
    context.user_data.clear()
    return ConversationHandler.END
