import re

def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            text = f.read()
            
        get_el = set(re.findall(r'getElementById\([\'"]([a-zA-Z0-9_-]+)[\'"]\)', text))
        query_sel = set(re.findall(r'querySelector\([\'"]#([a-zA-Z0-9_-]+)[\'"]\)', text))
        all_ids = get_el.union(query_sel)
        print(",".join(sorted(all_ids)))
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
