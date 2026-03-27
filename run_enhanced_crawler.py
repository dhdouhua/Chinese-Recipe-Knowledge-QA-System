import sys
from pathlib import Path
from enhanced_spider import EnhancedMeishijieSpider, EnhancedRecipe
from data_integrator import DataIntegrator, run_integration
import json


def run_enhanced_crawl_and_integrate(mode: str = "popular", max_recipes: int = 100):
    print("=" * 60)
    print("美食杰增强版爬虫 + 数据整合")
    print("=" * 60)
    
    spider = EnhancedMeishijieSpider(output_dir="crawled_data", image_dir="images")
    spider.load_existing()
    
    existing_count = len(spider.recipes)
    print(f"已有数据: {existing_count} 条")
    
    if mode == "popular":
        print("\n爬取热门菜品...")
        spider.crawl_popular_dishes()
    elif mode == "cuisine":
        print("\n按菜系爬取...")
        spider.crawl_by_cuisine()
    elif mode == "health":
        print("\n爬取养生菜品...")
        spider.crawl_health_dishes()
    elif mode == "all":
        print("\n爬取所有类型...")
        spider.crawl_popular_dishes()
        spider.crawl_by_cuisine()
        spider.crawl_health_dishes()
    
    spider.save_final()
    
    print(f"\n爬取完成:")
    print(f"  成功: {len(spider.recipes)} 条")
    print(f"  失败: {len(spider.failed_ids)} 条")
    print(f"  图片目录: {spider.image_dir}")
    
    print("\n" + "=" * 60)
    print("开始数据整合...")
    print("=" * 60)
    
    integrator = DataIntegrator()
    integrator.load_enhanced_data("crawled_data/enhanced_recipes.json")
    integrator.load_existing_foods()
    integrator.merge_data()
    
    stats = integrator.export_integrated_data()
    kg_data = integrator.generate_kg_data()
    
    print("\n" + "=" * 60)
    print("数据统计:")
    print("=" * 60)
    print(f"总菜品数: {stats['total_foods']}")
    print(f"有食材信息: {stats['foods_with_ingredients']}")
    print(f"有做法步骤: {stats['foods_with_steps']}")
    print(f"有描述: {stats['foods_with_description']}")
    print(f"有图片: {stats.get('foods_with_images', 0)}")
    print(f"有功效信息: {stats.get('foods_with_efficacy', 0)}")
    print(f"有营养信息: {stats.get('foods_with_nutrition', 0)}")
    print(f"有口味信息: {stats.get('foods_with_flavor', 0)}")
    print(f"有烹饪技巧: {stats.get('foods_with_tips', 0)}")
    
    print("\n菜系分布 (Top 10):")
    sorted_cuisines = sorted(stats['cuisine_distribution'].items(), key=lambda x: -x[1])[:10]
    for cuisine, count in sorted_cuisines:
        print(f"  {cuisine}: {count}")
    
    return integrator


if __name__ == "__main__":
    mode = "popular"
    if len(sys.argv) > 1:
        mode = sys.argv[1]
    
    valid_modes = ["popular", "cuisine", "health", "all"]
    if mode not in valid_modes:
        print(f"无效模式: {mode}")
        print(f"可用模式: {', '.join(valid_modes)}")
        sys.exit(1)
    
    run_enhanced_crawl_and_integrate(mode)
