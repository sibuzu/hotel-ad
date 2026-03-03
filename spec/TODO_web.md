1. use uv python env
2. use FastAPI
3. use tailwindcss for styling
4. create a web page under web/ folder
   - input select region of regions/ (you can hard code the list)
   - weather can be auto (use OpenWeatherMap API) or manual description input
   - click a button to get the result
   - 在等待生成文字時，顯示 generating...
   - text output
     - region
     - hotels (list of name, ad), hyperlink to hotel url
   - after text output is generated, show a button to generate image
   - use openrouter API (OPENROUTER_API_KEY in .env), model 可切換 (Banana 2 (Gemini 3.1 Flash Image), OpenAI DALL-E 3, etc) using to generate image
   - 在等待生成圖片時，顯示 generating...
5. 每個區域約有100家，依天氣選5家，因為天氣變化不大，每次選的5家都可能相同，有什麼技巧，可以讓 ai 選 5家時，每次可以多樣性一點。