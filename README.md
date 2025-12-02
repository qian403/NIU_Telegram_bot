# NIU Telegram Bot

一個基於 Python 的多功能 Telegram 機器人，使用 `uv` 進行套件管理。

## 功能特色

- ✨ 使用現代化的 `uv` 套件管理工具
- 🤖 基於 `python-telegram-bot` 框架
- 🔧 模組化設計，易於擴展
- 📝 完整的日誌記錄
- 🔒 環境變數配置管理
- 🎯 **自動爬取宜蘭大學活動並發布到頻道**
- ⏰ **每天早上 9:00 定時執行**

## 專案結構

```
NIU_Telegram_bot/
├── bot.py                  # 主程式
├── modules/                # 功能模組
│   ├── __init__.py
│   ├── crawler.py         # 活動爬蟲模組
│   └── data_manager.py    # 資料管理模組
├── data/                   # 資料目錄（由程式自動建立）
│   ├── activities.json    # 爬取的活動資料
│   └── sent_activities.json  # 已發送活動記錄
├── pyproject.toml         # 專案配置和依賴
├── .env.example           # 環境變數範例
├── .env                   # 環境變數（不會提交到 git）
├── .gitignore            # Git 忽略檔案
└── README.md             # 說明文件
```

## 快速開始

### 前置要求

- Python 3.13+
- [uv](https://github.com/astral-sh/uv) 套件管理工具

### 安裝 uv

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 設定步驟

1. **進入專案目錄**
   ```bash
   cd NIU_Telegram_bot
   ```

2. **安裝依賴**
   ```bash
   uv sync
   ```

3. **配置環境變數**
   
   複製 `.env.example` 並重新命名為 `.env`：
   ```bash
   cp .env.example .env
   ```
   
   編輯 `.env` 檔案，填入你的配置：
   ```env
   TELEGRAM_BOT_TOKEN=your_actual_bot_token_here
   TELEGRAM_CHANNEL=@niuccsys
   ```

4. **取得 Bot Token**
   
   - 在 Telegram 中搜尋 [@BotFather](https://t.me/botfather)
   - 發送 `/newbot` 指令
   - 依照指示建立新的 bot
   - 複製收到的 token 並貼到 `.env` 檔案中

5. **設定頻道權限**
   
   - 前往你的 Telegram 頻道（例如 @niuccsys）
   - 將 Bot 新增為管理員
   - 授予「發送訊息」權限

### 執行機器人

```bash
uv run bot.py
```

Bot 會在啟動後：
- 10 秒後執行首次活動檢查
- 每天早上 9:00 自動檢查並發布新活動

## 可用指令

- `/start` - 開始使用機器人
- `/help` - 顯示幫助訊息
- `/check_activities` - 手動檢查並發布新活動（測試用）
- `/stats` - 查看統計資訊

## 自動功能

### 活動爬取與發布

Bot 會自動執行以下任務：

1. **定時爬取**：每天早上 9:00 自動爬取宜蘭大學活動網站
2. **篩選活動**：只處理「報名中」的活動
3. **發布到頻道**：將新活動發布到指定的 Telegram 頻道
4. **避免重複**：已發布的活動不會重複發送

### 爬蟲特性

- ✅ 無頭模式執行（背景運行，不顯示瀏覽器）
- ✅ 設定真實瀏覽器 User-Agent
- ✅ 自動滾動頁面載入所有活動
- ✅ 提取活動編號、名稱、時間、地點等資訊
- ✅ HTML 格式美化訊息

## 開發指南

### 新增依賴

使用 `uv add` 指令新增套件：

```bash
uv add package-name
```

### 測試爬蟲模組

單獨測試爬蟲功能（會顯示瀏覽器）：

```bash
uv run modules/crawler.py
```

### 修改爬取時間

編輯 `bot.py` 中的定時設定：

```python
# 修改時間（小時, 分鐘, 秒）
job_queue.run_daily(
    check_and_post_activities,
    time=time(hour=9, minute=0, second=0),  # 改成你想要的時間
    name="daily_activity_check"
)
```

### 資料管理

- `data/sent_activities.json`：記錄已發送的活動編號
- `data/activities.json`：最近一次爬取的所有活動資料

如需清空已發送記錄：
```bash
rm data/sent_activities.json
```

## 技術棧

- **Python 3.13+** - 程式語言
- **uv** - 套件管理工具
- **python-telegram-bot 22.5** - Telegram Bot 框架（含 job-queue）
- **python-dotenv** - 環境變數管理
- **DrissionPage 4.1** - 網頁爬蟲框架

## 授權

此專案採用 MIT 授權。

## 貢獻

歡迎提交 Issue 和 Pull Request！

## 聯絡方式

如有問題或建議，請開啟 Issue 討論。
