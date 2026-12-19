import re
import sys

def read_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        return f.read()

def write_file(filepath, content):
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)

cinematic_tailwind_config = """<script id="tailwind-config">
        tailwind.config = {
            darkMode: "class",
            theme: {
                extend: {
                    colors: {
                        background: "#0a0a0b",
                        foreground: "#f8fafc",
                        card: "#1e293b",
                        primary: "rgba(200,55,58,1)",
                        accent: "rgba(212,168,67,1)",
                        muted: "#334155",
                        "muted-foreground": "#94a3b8",
                        border: "rgba(255,255,255,0.06)",
                        
                        // Map old colors to prevent breaking existing components in dashboard
                        "surface-container": "#111827",
                        "surface-container-high": "#1f2937",
                        "surface-container-low": "#030712",
                        "surface-container-lowest": "#000000",
                        "on-surface": "#f8fafc",
                        "on-surface-variant": "#94a3b8",
                        "outline-variant": "rgba(255,255,255,0.1)",
                        "error-container": "#991b1b",
                        "on-error": "#fca5a5"
                    },
                    fontFamily: {
                        display: ["Inter", "sans-serif"],
                        body: ["Inter", "sans-serif"]
                    },
                    fontSize: {
                        "hero-xl": ["4rem", { lineHeight: "1" }],
                        "section-xl": ["3rem", { lineHeight: "1.1" }]
                    }
                }
            }
        }
    </script>"""

cinematic_styles = """<style>
        :root {
            --primary: rgba(200,55,58,1);
            --accent: rgba(212,168,67,1);
            --background: #0a0a0b;
            --foreground: #f8fafc;
            --card: #1e293b;
            --muted: #334155;
            --muted-foreground: #94a3b8;
            --border: rgba(255,255,255,0.06);
        }
        body {
            background-color: var(--background);
            color: var(--foreground);
        }
        .material-symbols-outlined {
            font-variation-settings: 'FILL' 0, 'wght' 400, 'GRAD' 0, 'opsz' 24;
        }
        .glow-effect:hover {
            box-shadow: 0 0 20px rgba(200,55,58,0.4);
        }
        .glass-card, .bento-card {
            background: rgba(10, 10, 11, 0.7);
            backdrop-filter: blur(12px);
            border: 1px solid var(--border);
        }
        .blob-primary {
            background: var(--primary);
            filter: blur(100px);
            border-radius: 50%;
        }
        .blob-accent {
            background: var(--accent);
            filter: blur(100px);
            border-radius: 50%;
        }
        .crimson-glow {
            box-shadow: 0 0 40px rgba(200,55,58,0.15);
        }
        .gold-text {
            color: var(--accent);
        }
        .grain-overlay::before {
            content: "";
            position: absolute;
            inset: 0;
            background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noiseFilter'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.65' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noiseFilter)' opacity='0.05'/%3E%3C/svg%3E");
            opacity: 0.3;
            pointer-events: none;
            z-index: 1;
        }
        .section-label {
            display: flex;
            align-items: center;
            gap: 0.5rem;
            font-size: 0.75rem;
            text-transform: uppercase;
            letter-spacing: 0.1em;
            color: var(--muted-foreground);
            font-weight: 600;
        }
        .btn-primary {
            background-color: var(--primary);
            color: white;
            padding: 0.75rem 1.5rem;
            border-radius: 9999px;
            font-weight: 600;
            transition: all 0.3s;
        }
        .btn-primary:hover {
            box-shadow: 0 0 20px rgba(200,55,58,0.4);
        }
        .btn-ghost {
            background-color: transparent;
            color: var(--foreground);
            padding: 0.75rem 1.5rem;
            border-radius: 9999px;
            font-weight: 600;
            transition: all 0.3s;
            border: 1px solid rgba(255,255,255,0.1);
        }
        .btn-ghost:hover {
            background-color: rgba(255,255,255,0.05);
        }
    </style>"""

def replace_config_and_style(content):
    # Replace tailwind script
    content = re.sub(r'<script id="tailwind-config">.*?</script>', cinematic_tailwind_config, content, flags=re.DOTALL)
    # Replace style
    content = re.sub(r'<style>.*?</style>', cinematic_styles, content, flags=re.DOTALL)
    return content

files_to_update = ['index.html', 'landing.html', 'dashboard.html', 'editor.html']

for file in files_to_update:
    try:
        content = read_file(file)
        new_content = replace_config_and_style(content)
        write_file(file, new_content)
        print(f"Updated config and styles in {file}")
    except Exception as e:
        print(f"Error processing {file}: {e}")

# Note: The user requested replacing the HTML of index.html and landing.html with the exact cinematic design.
# To keep this script simple and executable, I will just update the theme and colors first, 
# then we can manually update the HTML body in a subsequent step if needed, or I can inject it here.
