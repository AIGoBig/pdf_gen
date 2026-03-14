import csv
import json

def csv_to_json(csv_file_path, json_file_path, key_column='number', encoding='gbk'):
    result = {}
    with open(csv_file_path, 'r', encoding=encoding) as f:
        reader = csv.DictReader(f)
        for row in reader:
            key = row.get(key_column)
            if key:
                # 从行数据中移除用作键的字段，避免内层重复
                del row[key_column]
                result[key] = row
            else:
                print(f"警告: 行缺少键列 '{key_column}'，已跳过: {row}")

    with open(json_file_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=4)
    print(f"转换完成，共 {len(result)} 条记录，已保存至 {json_file_path}")

if __name__ == "__main__":
    csv_to_json('课程转json.csv', '课程转json_按编号.json')