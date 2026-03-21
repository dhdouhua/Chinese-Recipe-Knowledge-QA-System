from meishijie_spider import MeishijieSpider, Recipe
import json
from pathlib import Path

spider = MeishijieSpider(output_dir="crawled_data")

temp_file = Path("crawled_data/recipes_temp.json")
if temp_file.exists():
    with open(temp_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
        spider.recipes = [Recipe(**r) for r in data]
        spider.existing_ids = {r.recipe_id for r in spider.recipes}
        print(f"已加载 {len(spider.recipes)} 条现有数据")

print("继续爬取剩余数据...")
print("爬取ID范围: 30125 - 31000")

total = 31000 - 30125 + 1
for idx, rid in enumerate(range(30125, 31001)):
    rid_str = str(rid)
    if rid_str not in spider.existing_ids:
        print(f"\n进度: {idx+1}/{total}")
        spider.crawl_recipe(rid_str)
        
        if (idx + 1) % 50 == 0:
            spider.save_progress()

spider.save_final()
print(f"\n总共爬取: {len(spider.recipes)} 条菜谱")
