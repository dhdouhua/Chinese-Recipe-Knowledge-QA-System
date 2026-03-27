"""
将integrated_data完整导入到Neo4j知识图谱
"""
from neo4j_kg import Neo4jKnowledgeGraph

def main():
    print("=" * 60)
    print("Neo4j 数据导入工具")
    print("=" * 60)
    
    kg = Neo4jKnowledgeGraph()
    
    if not kg.driver:
        print("错误: 无法连接到Neo4j数据库")
        print("请确保Neo4j服务已启动，并检查config.py中的连接配置")
        return False
    
    print("\n当前数据库状态:")
    stats = kg.get_stats()
    print(f"  - 菜品数量: {stats.get('food_count', 0)}")
    print(f"  - 菜系数量: {stats.get('cuisine_count', 0)}")
    print(f"  - 食材数量: {stats.get('ingredient_count', 0)}")
    
    print("\n开始导入integrated_data...")
    success = kg.import_from_integrated_data("integrated_data/foods_integrated.json")
    
    if success:
        print("\n导入完成!")
        stats = kg.get_stats()
        print(f"最终统计:")
        print(f"  - 菜品数量: {stats.get('food_count', 0)}")
        print(f"  - 菜系数量: {stats.get('cuisine_count', 0)}")
        print(f"  - 食材数量: {stats.get('ingredient_count', 0)}")
        
        print("\n测试查询:")
        food_info = kg.get_food_full_info("宫保鸡丁")
        if food_info:
            print(f"  - 宫保鸡丁: {food_info.get('cuisine_type')}, 食材: {food_info.get('main_ingredients')}")
        
        food_info = kg.get_food_full_info("麻婆豆腐")
        if food_info:
            print(f"  - 麻婆豆腐: {food_info.get('cuisine_type')}, 食材: {food_info.get('main_ingredients')}")
    
    kg.close()
    return success

if __name__ == "__main__":
    main()
