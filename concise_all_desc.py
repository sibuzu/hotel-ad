"""
concise_all_desc.py
===================
批次處理 data/hotels/ 目錄下的所有 HTML 檔案，
透過 concise_hotel_desc 解析後，將結果存入 data/desc/ 目錄。

Usage:
    python concise_all_desc.py
"""

import json
from pathlib import Path

# 載入原本的解析核心功能
from concise_hotel_desc import parse, _html_to_filename, OUTPUT_DIR

def main() -> None:
    # 設定要掃描的目錄
    hotels_dir = Path(__file__).parent / "data" / "hotels"
    
    if not hotels_dir.exists():
        print(f"❌ 找不到目錄: {hotels_dir}")
        return

    # 確保輸出目錄存在
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # 取得所有的 html 檔案
    html_files = list(hotels_dir.glob("*.html"))
    
    if not html_files:
        print(f"⚠️ 在 {hotels_dir} 中找不到任何 HTML 檔案。")
        return

    print(f"🕵️‍♂️ 總共找到 {len(html_files)} 個 HTML 檔案，準備開始解析...\n")

    success_count = 0
    fail_count = 0

    for html_path in html_files:
        print(f"📄 正在解析: {html_path.name}")
        try:
            # 呼叫 concise_hotel_desc.py 中的 parse 方法來抓取資料
            data = parse(html_path)
            
            # 使用相同的命名規則產生 json 檔名
            output_name = _html_to_filename(html_path)
            output_path = OUTPUT_DIR / output_name
            
            # 寫入 JSON
            output_path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            
            success_count += 1
            print(f"   ✅ 輸出: {output_path.name} (找到 {len(data.get('amenities', []))} 項設施)")
        except Exception as e:
            fail_count += 1
            print(f"   ❌ 解析或寫入失敗: {e}")
            
    print("-" * 40)
    print(f"🎉 批次處理完成！成功: {success_count} 個，失敗: {fail_count} 個")

if __name__ == "__main__":
    main()
