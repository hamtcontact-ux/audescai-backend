import os
import zlib

def main():
    objects_dir = '.git/objects'
    found = []
    
    for root, dirs, files in os.walk(objects_dir):
        if root.endswith('info') or root.endswith('pack'):
            continue
        for file in files:
            path = os.path.join(root, file)
            try:
                with open(path, 'rb') as f:
                    compressed = f.read()
                decompressed = zlib.decompress(compressed)
                
                # Check if it's a blob and contains our marker
                if decompressed.startswith(b'blob '):
                    # split the header
                    header_end = decompressed.find(b'\0')
                    content = decompressed[header_end+1:]
                    
                    if b'function renderTimeline' in content:
                        print(f"Found match in object: {path}")
                        with open(f'recovered_{file}.html', 'wb') as out:
                            out.write(content)
                        found.append(file)
            except Exception as e:
                pass
                
    if not found:
        print("No matches found.")
    else:
        print(f"Found {len(found)} versions. Saved to recovered_*.html")

if __name__ == '__main__':
    main()
