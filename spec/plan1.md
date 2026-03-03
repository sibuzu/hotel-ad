# 透過天氣預測推薦飯店並生成 FB 廣告功能實作計畫

這個功能將接收使用者的天氣與地區輸入（例如：「礁溪，下大雨、氣溫 18 度」），從已爬取的 JSON 檔案中篩選出 5 間適合的飯店，並利用 LLM (大型語言模型) 自動撰寫一篇吸引人的 Facebook 廣告文案。

## User Review Required
> [!IMPORTANT]
> 此功能需要呼叫 LLM API。請問您希望使用哪一家的模型？
> 1. **Google Gemini** (使用 `google-genai` 套件，需要 `GEMINI_API_KEY`)
> 2. **OpenAI ChatGPT** (使用 `openai` 套件，需要 `OPENAI_API_KEY`)
> 
> 請回覆您的選擇，我會在執行階段幫您安裝對應的套件並撰寫程式碼。

## Proposed Changes
### hotel-ad 專案環境與主程式
我們將新增一支 Python 腳本來處理意圖理解、飯店過濾與文案生成。

#### [NEW] recommend_hotel_ad.py
這支程式的主要流程如下：
1. **載入資料與環境變數**: 載入 `data/desc/` 底下的所有飯店 JSON 資料，並初始化 LLM Client。
2. **意圖解析 (LLM)**: 將使用者的輸入字串（例如：「礁溪，下大雨、氣溫 18 度」）交給 LLM 解析，提取出「目標地區 (礁溪)」與「天氣情境 (大雨、低溫)」。
3. **初階過濾 (Python Rule-based)**: 尋找地址或名稱中符合「目標地區」的飯店，縮小候選名單，以免把全部 900 多家飯店餵給 LLM 導致 Token 超載。
4. **進階挑選 (LLM)**: 將過濾後的飯店名單（含名稱、評分、設施、描述）和天氣情境一起發送給 LLM，請它挑出「最適合該天氣情境的 5 家飯店」（例如：下雨天有溫泉、室內遊樂設施的優先）。
5. **產生 FB 廣告文案 (LLM)**: 利用挑選出的 5 家飯店特點與當前天氣，請 LLM 撰寫一篇生動、吸引人的 Facebook 貼文（包含 Emoji 和 Hashtag）。
6. **輸出結果**: 在終端機印出最終的文案，也可選擇性存入檔案中。

#### [MODIFY] pyproject.toml
視您選擇的 LLM 模型，使用 `uv add` 新增對應的套件 (`google-genai` 或 `openai`) 及其相依套件 (`python-dotenv` 來讀取 API KEY)。

## Verification Plan
### Automated Tests
* 因為涉及 LLM API 生成，屬於動態內容，沒有絕對標準答案。故不撰寫死板的 Unit Test。
### Manual Verification
1. 準備好對應的環境變數檔案 `.env`（內含 API_KEY）。
2. 在終端機執行指令驗證：
   `python recommend_hotel_ad.py "礁溪，下大雨、氣溫 18 度"`
3. 觀察終端機輸出的 FB 廣告文案是否：
   * 確實推薦了位於「礁溪」的 5 間飯店。
   * 會提及「天氣冷、下大雨」的情境，並強調飯店內的溫泉或室內設施等。
   * 文案風格適合發佈在 Facebook。
