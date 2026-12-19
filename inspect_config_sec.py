import sys
sys.stdout.reconfigure(encoding='utf-8')
with open('admin.html', 'r', encoding='utf-8') as f:
    text = f.read()

idx = text.find('id="calc-vision-tokens"')
print(text[idx-200:idx+600])
