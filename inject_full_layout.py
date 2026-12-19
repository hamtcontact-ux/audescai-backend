import re

def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            content = f.read()

        # Find where settings-modal starts, which is exactly after </main>
        idx = content.find('<div id="settings-modal"')
        if idx == -1:
            print("Error: Could not find settings-modal")
            return
            
        script_part = content[idx:]

        # New style overrides based on Rocket layout
        new_style = """
    <script src="https://unpkg.com/lucide@latest"></script>
    <style>
        :root {
            --primary: #C8373A; /* rgba(200,55,58,1) */
            --primary-foreground: #ffffff;
            --accent: #d4a843; /* rgba(212,168,67,1) */
            --background: #09090b;
            --foreground: #fafafa;
            --card: #09090b;
            --card-foreground: #fafafa;
            --popover: #09090b;
            --popover-foreground: #fafafa;
            --muted: #27272a;
            --muted-foreground: #a1a1aa;
            --border: #27272a;
            --input: #18181b;
            
            --block-blue: #3b82f6;
            --block-green: #22c55e;
            --block-orange: #f97316;
            --block-yellow: #eab308;
            --block-purple: #a855f7;
            --block-teal: #14b8a6;
        }
        body {
            background-color: var(--background);
            color: var(--foreground);
            font-family: 'Inter', sans-serif;
        }
        
        .glass-card, .bento-card {
            background: rgba(10, 10, 11, 0.7);
            backdrop-filter: blur(12px);
            border: 1px solid var(--border);
        }
        .btn-primary { background-color: var(--primary); color: white; padding: 0.75rem 1.5rem; border-radius: 9999px; font-weight: 600; transition: all 0.3s; }
        .btn-ghost { background-color: transparent; color: var(--foreground); padding: 0.75rem 1.5rem; border-radius: 9999px; font-weight: 600; transition: all 0.3s; border: 1px solid rgba(255,255,255,0.1); }
        .panel-section { padding: 16px; border-bottom: 1px solid var(--border); }
        .text-label-xs { font-size: 0.7rem; font-weight: 600; color: var(--muted-foreground); letter-spacing: 0.05em; }
        .scrollbar-thin::-webkit-scrollbar { width: 6px; height: 6px; }
        .scrollbar-thin::-webkit-scrollbar-track { background: transparent; }
        .scrollbar-thin::-webkit-scrollbar-thumb { background: var(--muted); border-radius: 10px; }
    </style>
</head>
<body class="bg-background text-foreground h-screen w-screen overflow-hidden flex flex-col">
    <header class="flex items-center gap-0 h-12 px-3 border-b border-border bg-card flex-shrink-0 z-30">
      <div class="flex items-center gap-2 min-w-0">
        <a href="dashboard.html" class="flex items-center gap-1.5 text-muted-foreground hover:text-foreground transition-colors px-2 py-1.5 rounded hover:bg-muted text-sm font-medium flex-shrink-0" title="Volver a proyectos">
          <i data-lucide="chevron-left" class="w-4 h-4"></i>
          <span class="tabular-nums font-tabular text-sm">28</span>
        </a>
        <div class="w-px h-5 bg-border flex-shrink-0"></div>
        <div class="flex items-center gap-2 min-w-0 px-2">
          <div class="flex items-center gap-1.5">
             <i data-lucide="video" class="w-5 h-5 text-accent"></i>
            <span class="font-semibold text-sm text-foreground truncate max-w-[160px]">CineParaCiegos</span>
          </div>
        </div>
        <div class="flex items-center gap-1.5 text-muted-foreground ml-1 flex-shrink-0">
            <i data-lucide="clock" class="w-3 h-3"></i>
            <span class="text-xs">Guardado hace 2m</span>
        </div>
      </div>
      <div class="flex-1"></div>
      <button id="config-btn" class="flex items-center gap-1.5 px-3 py-1.5 rounded text-muted-foreground hover:text-foreground hover:bg-muted transition-colors text-sm font-medium">
        <i data-lucide="settings" class="w-3.5 h-3.5"></i>
        <span>Configuración</span>
      </button>
      <div class="w-px h-5 bg-border mx-2 flex-shrink-0"></div>
      <div class="flex items-center gap-2 flex-shrink-0 relative">
        <button id="render-btn" class="flex items-center gap-1.5 px-3 py-1.5 bg-[#C8373A] text-white rounded text-sm font-semibold hover:bg-red-700 active:scale-95 transition-all duration-150">
          <i data-lucide="refresh-cw" class="w-3.5 h-3.5"></i>
          <span>Volver a Renderizar</span>
        </button>
        <button id="export-mp3-btn" class="flex items-center gap-1.5 px-3 py-1.5 border border-border text-foreground rounded text-sm font-medium hover:bg-muted active:scale-95 transition-all duration-150">
          <i data-lucide="download" class="w-3.5 h-3.5 text-accent"></i>
          <span>Exportar Audio</span>
        </button>
        <button id="export-adv-btn" class="flex items-center gap-1.5 px-3 py-1.5 border border-border text-foreground rounded text-sm font-medium hover:bg-muted active:scale-95 transition-all duration-150">
          <i data-lucide="folder-down" class="w-3.5 h-3.5"></i>
          <span>Descargar Proyecto</span>
        </button>
        <div id="export-dropdown" class="hidden absolute right-0 top-full mt-2 w-64 bg-card border border-border rounded-lg shadow-2xl z-50 py-1">
            <button id="export-srt-btn" class="w-full text-left px-4 py-3 text-sm text-foreground hover:bg-muted transition-colors flex items-center gap-2">
                <i data-lucide="subtitles" class="w-4 h-4 text-primary"></i>
                Descargar guión técnico (.srt)
            </button>
        </div>
        <div class="w-px h-5 bg-border flex-shrink-0"></div>
        <button class="p-1.5 rounded text-muted-foreground hover:text-foreground hover:bg-muted transition-colors">
          <i data-lucide="layout-grid" class="w-4 h-4"></i>
        </button>
      </div>
    </header>

    <main class="flex flex-1 overflow-hidden">
        <div class="flex flex-col flex-1 overflow-hidden relative">
            
            <div class="flex-1 bg-black relative overflow-hidden flex items-center justify-center min-h-0">
                <video id="main-video" class="w-full h-full object-contain z-10" preload="metadata" playsinline>
                    <source id="video-source" src="" type="video/mp4">
                </video>
                
                <div class="absolute top-3 left-3 z-20">
                    <span class="timecode font-mono text-sm font-semibold text-white bg-black/60 px-2 py-0.5 rounded flex items-center gap-2">
                        <span class="w-2 h-2 rounded-full bg-error animate-pulse"></span>
                        <span id="video-timecode">00:00.00 / 00:00.00</span>
                    </span>
                </div>
            </div>
            
            <div class="h-12 bg-card border-y border-border flex items-center px-4 gap-3 shrink-0 z-20">
                <button id="video-play-btn" class="w-8 h-8 rounded-full bg-primary text-white flex items-center justify-center hover:bg-primary/90 transition-colors">
                    <i data-lucide="play" class="w-4 h-4 ml-0.5" id="video-play-icon"></i>
                </button>
                <button id="video-prev-btn" class="text-muted-foreground hover:text-foreground transition-colors">
                    <i data-lucide="skip-back" class="w-4 h-4"></i>
                </button>
                <button id="video-next-btn" class="text-muted-foreground hover:text-foreground transition-colors">
                    <i data-lucide="skip-forward" class="w-4 h-4"></i>
                </button>
                <div class="w-px h-4 bg-border mx-2"></div>
                <button id="video-volume-btn" class="text-muted-foreground hover:text-foreground transition-colors">
                    <i data-lucide="volume-2" class="w-4 h-4" id="video-volume-icon"></i>
                </button>
                <input id="video-scrubber" type="range" class="flex-1 mx-4 accent-primary" value="0" min="0" max="100" step="0.1">
                <button id="add-block-btn" class="flex items-center gap-1.5 px-3 py-1.5 bg-muted text-foreground border border-border rounded text-sm font-medium hover:bg-muted/80 transition-colors">
                    <i data-lucide="plus" class="w-4 h-4"></i> Nuevo Bloque
                </button>
                <button id="video-fullscreen-btn" class="text-muted-foreground hover:text-foreground transition-colors ml-2">
                    <i data-lucide="maximize" class="w-4 h-4"></i>
                </button>
            </div>

            <div class="h-48 bg-card flex flex-col shrink-0 relative overflow-hidden">
                <div id="timeline-ruler" class="h-6 bg-muted/30 border-b border-border flex items-end relative overflow-hidden text-[10px] text-muted-foreground font-mono">
                </div>
                
                <div id="timeline-canvas" class="flex-1 relative overflow-x-auto overflow-y-hidden" style="background-color: #0d0d0d;">
                    <div class="absolute inset-0 flex flex-col pointer-events-none">
                        <div class="h-12 border-b border-white/5 flex relative px-2">
                            <div class="w-32 flex-shrink-0 flex items-center gap-2 text-xs text-muted-foreground bg-black/50 pl-2">
                                <i data-lucide="film" class="w-3 h-3"></i> Video Principal
                            </div>
                            <div class="flex-1 relative">
                                <div id="timeline-video-block" class="absolute top-1 bottom-1 left-0 right-0 bg-[#2b3a4a] rounded border border-[#3b4a5a] opacity-60"></div>
                            </div>
                        </div>
                        <div class="h-16 border-b border-white/5 relative px-2">
                            <canvas id="timeline-audio-track" class="w-full h-full opacity-40"></canvas>
                        </div>
                    </div>
                </div>
                
                <div id="timeline-playhead" class="absolute top-0 bottom-0 w-px bg-red-500 z-30 pointer-events-none" style="left: 0%;">
                    <div class="absolute top-0 -translate-x-1/2 w-0 h-0 border-l-[6px] border-l-transparent border-r-[6px] border-r-transparent border-t-[8px] border-t-red-500"></div>
                </div>
            </div>
        </div>

        <aside id="editSidebar" class="w-[300px] flex-shrink-0 border-l border-border bg-card flex flex-col overflow-hidden hidden">
            <div class="flex items-center justify-between px-4 py-3 border-b border-border flex-shrink-0">
                <div class="flex items-center gap-2">
                    <div class="w-2.5 h-2.5 rounded-full flex-shrink-0 bg-[#3b82f6]"></div>
                    <h2 class="text-sm font-semibold text-foreground">Co-Creación Humana</h2>
                </div>
                <button onclick="document.getElementById('editSidebar').classList.add('hidden')" class="text-muted-foreground hover:text-foreground transition-colors p-0.5 rounded" title="Cerrar panel">
                    <i data-lucide="x" class="w-4 h-4"></i>
                </button>
            </div>
            
            <div class="flex-1 overflow-y-auto scrollbar-thin">
                <div class="panel-section">
                    <div class="flex items-center gap-3">
                        <div class="flex-1">
                            <p class="text-label-xs mb-1.5">INICIO</p>
                            <input id="startTime" type="text" class="timecode font-mono text-lg font-bold text-foreground bg-transparent border-none outline-none w-full focus:text-accent transition-colors p-0 focus:ring-0" placeholder="00:00.00" spellcheck="false">
                        </div>
                        <div class="flex-1">
                            <p class="text-label-xs mb-1.5">FIN</p>
                            <input id="endTime" type="text" class="timecode font-mono text-lg font-bold text-foreground bg-transparent border-none outline-none w-full focus:text-accent transition-colors p-0 focus:ring-0" placeholder="00:00.00" spellcheck="false">
                        </div>
                    </div>
                </div>

                <div class="panel-section">
                    <p class="text-label-xs mb-2 flex items-center gap-1.5"><i data-lucide="mic" class="w-3 h-3"></i> VOZ DE IA</p>
                    <select id="voiceSelect" class="w-full bg-input border border-border rounded text-sm text-foreground focus:border-muted-foreground focus:ring-0 py-2 px-3">
                        <option value="es-ES-AlvaroNeural">es-ES-AlvaroNeural (Masculino)</option>
                        <option value="es-ES-ElviraNeural">es-ES-ElviraNeural (Femenino)</option>
                        <option value="es-MX-JorgeNeural">es-MX-JorgeNeural (Masculino MX)</option>
                        <option value="es-MX-DaliaNeural">es-MX-DaliaNeural (Femenino MX)</option>
                    </select>
                    
                    <button id="test-voice-btn" class="mt-2 w-full flex items-center justify-center gap-2 px-3 py-2 border border-border rounded text-sm text-muted-foreground hover:text-foreground hover:bg-muted transition-colors">
                        <i data-lucide="play" class="w-3 h-3" id="test-voice-icon"></i>
                        <span>Previsualizar voz</span>
                    </button>
                    
                    <div id="mini-visualizer" class="hidden mt-2 h-6 flex items-end justify-center gap-1">
                    </div>
                    <p id="voice-test-status" class="hidden text-xs text-accent mt-2 text-center font-medium"><span id="voice-test-text">Reproduciendo demo...</span></p>
                </div>

                <div class="panel-section">
                    <p class="text-label-xs mb-2">VELOCIDAD DE VOZ</p>
                    <select id="voiceRateSelect" class="w-full bg-input border border-border rounded text-sm text-foreground focus:border-muted-foreground focus:ring-0 py-2 px-3">
                        <option value="-40%">Muy lento (-40%)</option>
                        <option value="-20%">Lento (-20%)</option>
                        <option value="+0%" selected>Normal (Estándar)</option>
                        <option value="+20%">Rápido (+20%)</option>
                        <option value="+40%">Muy rápido (+40%)</option>
                    </select>
                </div>

                <div class="panel-section">
                    <div class="flex items-center justify-between mb-2">
                        <p class="text-label-xs">TEXTO DE AUDIODESCRIPCIÓN</p>
                    </div>
                    <textarea id="adText" rows="6" class="w-full bg-input border border-border rounded px-3 py-2.5 text-sm text-foreground placeholder:text-muted-foreground resize-none focus:outline-none focus:border-muted-foreground focus:ring-0 transition-colors leading-relaxed scrollbar-thin" placeholder="Describe lo que ocurre en escena..."></textarea>
                    <p id="lengthWarning" class="text-xs text-yellow-500 mt-1 hidden"><i data-lucide="alert-circle" class="w-3 h-3 inline mr-1"></i>El texto es demasiado largo para el bloque.</p>
                </div>

                <div class="panel-section flex gap-2">
                    <button id="delete-block-btn" class="flex items-center gap-1.5 px-3 py-2 bg-red-500/10 text-red-500 border border-red-500/30 rounded text-sm font-medium hover:bg-red-500/20 active:scale-95 transition-all">
                        <i data-lucide="trash-2" class="w-3 h-3"></i> Eliminar
                    </button>
                    <button id="apply-block-btn" class="flex-1 flex items-center justify-center gap-1.5 px-3 py-2 bg-primary text-white rounded text-sm font-semibold hover:bg-red-700 active:scale-95 transition-all">
                        <i data-lucide="check-square" class="w-3 h-3"></i> Audiodescribir
                    </button>
                </div>
            </div>
        </aside>
    </main>

"""

        # We also need to get everything before </head> to keep Firebase, tailwind config, etc.
        head_end_idx = content.find('</head>')
        if head_end_idx == -1:
            print("Error: Could not find </head>")
            return
            
        head_part = content[:head_end_idx]
        # Remove old internal <style> block from head_part, but keep the rest
        head_part = re.sub(r'<style>.*?</style>', '', head_part, flags=re.DOTALL)
        
        # We need to make sure lucide is initialized.
        # We inject lucide.createIcons() into DOMContentLoaded logic of script_part
        # Wait, the best place is just before </body>
        script_part = script_part.replace('</body>', '<script>document.addEventListener("DOMContentLoaded", () => { lucide.createIcons(); });</script></body>')
        
        final_html = head_part + new_style + script_part

        with open('editor.html', 'w', encoding='utf-8') as f:
            f.write(final_html)

        print("HTML rewritten successfully.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
