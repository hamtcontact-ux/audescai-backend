import re

def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            content = f.read()

        split_marker = '<!-- Rendering Overlay -->'
        if split_marker not in content:
            print("Error: Could not find split marker.")
            return
            
        html_part, script_part = content.split(split_marker, 1)

        # 1. HIDE ON MOBILE & REMOVE "Guardado hace 2m"
        # Hide track headers
        html_part = html_part.replace(
            'class="w-48 bg-surface border-r border-white/5 flex flex-col shrink-0 sticky left-0 z-20 shadow-[4px_0_12px_rgba(0,0,0,0.5)]"',
            'class="w-48 bg-surface border-r border-white/5 hidden md:flex flex-col shrink-0 sticky left-0 z-20 shadow-[4px_0_12px_rgba(0,0,0,0.5)]"'
        )
        
        # Hide config and export on mobile (find the flex gap container in header)
        html_part = re.sub(
            r'(<div class="flex items-center gap-4[^>]*>)',
            r'\1 <!-- md wrapper added -->',
            html_part
        )
        # It's safer to just find the config-btn and export buttons and hide them
        html_part = html_part.replace('id="config-btn"\n                class="', 'id="config-btn"\n                class="hidden md:flex ')
        html_part = html_part.replace('id="export-dropdown-container"\n                class="', 'id="export-dropdown-container"\n                class="hidden md:block ')
        
        # Remove Guardado hace 2m (or hide it)
        html_part = re.sub(r'<span[^>]*>Guardado hace 2m</span>', '', html_part)
        html_part = html_part.replace('Guardado', '') # Catch any other hardcoded Guardado text if it was different

        # 2. INSERT RESIZER
        # Find the end of the video section. The timeline section follows it.
        timeline_marker = '<section class="h-64 bg-surface-container-low border-t border-white/10 flex flex-col shrink-0"'
        timeline_marker_new = '<section id="timeline-section" class="h-64 bg-surface-container-low border-t border-white/10 flex flex-col shrink-0"'
        
        resizer_html = """
        <!-- Drag Resizer -->
        <div id="video-resizer" class="h-2 cursor-row-resize bg-surface-container-highest border-y border-white/5 flex items-center justify-center shrink-0 hover:bg-primary/50 transition-colors z-50">
            <div class="w-12 h-1 bg-white/30 rounded-full pointer-events-none"></div>
        </div>
        """
        html_part = html_part.replace(timeline_marker, resizer_html + timeline_marker_new)

        # 3. CUSTOM DROPDOWNS
        # We need to replace the native selects in the sidebar
        # Voice Select Replacement
        custom_voice_dropdown = """
        <div class="relative w-full" id="custom-voice-dropdown">
            <select class="hidden" id="voiceSelect">
                <!-- Opciones se llenan por JS o estaticas, ahora estaticas -->
                <option value="es-ES-AlvaroNeural">es-ES-AlvaroNeural</option>
                <option value="es-ES-ElviraNeural">es-ES-ElviraNeural</option>
                <option value="es-MX-DaliaNeural">es-MX-DaliaNeural</option>
                <option value="es-MX-JorgeNeural">es-MX-JorgeNeural</option>
                <option value="es-US-AlonsoNeural">es-US-AlonsoNeural</option>
            </select>
            <button id="voice-dropdown-btn" class="w-full bg-[#1a1b1e] border border-white/10 rounded-lg px-4 py-3 text-left flex items-center justify-between hover:bg-white/5 transition-colors focus:outline-none focus:border-primary">
                <span id="voice-dropdown-label" class="font-label-md text-on-surface truncate">es-ES-AlvaroNeural — Voz Masculina...</span>
                <span class="material-symbols-outlined text-on-surface-variant text-[18px]">expand_more</span>
            </button>
            <div id="voice-dropdown-menu" class="hidden absolute top-full left-0 w-full mt-1 bg-[#1a1b1e] border border-white/10 rounded-lg shadow-2xl z-50 max-h-64 overflow-y-auto py-2">
                <!-- Injected via JS -->
            </div>
        </div>
        """
        
        custom_speed_dropdown = """
        <div class="relative w-full" id="custom-speed-dropdown">
            <select class="hidden" id="voiceRateSelect">
                <option value="-40%">-40%</option>
                <option value="-20%">-20%</option>
                <option value="+0%">+0%</option>
                <option value="+20%">+20%</option>
                <option value="+40%">+40%</option>
            </select>
            <button id="speed-dropdown-btn" class="w-full bg-[#1a1b1e] border border-white/10 rounded-lg px-4 py-3 text-left flex items-center justify-between hover:bg-white/5 transition-colors focus:outline-none focus:border-primary">
                <span id="speed-dropdown-label" class="font-label-md text-on-surface">Normal (Estándar)</span>
                <span class="material-symbols-outlined text-on-surface-variant text-[18px]">expand_more</span>
            </button>
            <div id="speed-dropdown-menu" class="hidden absolute top-full left-0 w-full mt-1 bg-[#1a1b1e] border border-white/10 rounded-lg shadow-2xl z-50 py-2">
                <!-- Injected via JS -->
            </div>
        </div>
        """
        
        # Replace the original voice select
        html_part = re.sub(r'<select[^>]*id="voiceSelect"[^>]*>.*?</select>', custom_voice_dropdown, html_part, flags=re.DOTALL)
        
        # Replace the original speed select
        html_part = re.sub(r'<select[^>]*id="voiceRateSelect"[^>]*>.*?</select>', custom_speed_dropdown, html_part, flags=re.DOTALL)


        # 4. JAVASCRIPT INJECTIONS
        # Zoom logic: change const PX_PER_SEC to let PX_PER_SEC
        script_part = script_part.replace('const PX_PER_SEC = 10;', 'let PX_PER_SEC = 10;')
        
        # We need a new script block injected at the bottom to handle the new UI features (Dropdowns, Resizer, Zoom)
        js_injection = """
        // --- NUEVAS FUNCIONES UI ---
        
        // 1. Resizer
        const resizer = document.getElementById('video-resizer');
        const timelineSection = document.getElementById('timeline-section');
        let isResizing = false;
        let startY = 0;
        let startHeight = 0;
        
        if (resizer && timelineSection) {
            resizer.addEventListener('pointerdown', (e) => {
                isResizing = true;
                startY = e.clientY;
                startHeight = timelineSection.getBoundingClientRect().height;
                document.body.style.cursor = 'row-resize';
                e.preventDefault();
            });
            
            document.addEventListener('pointermove', (e) => {
                if (!isResizing) return;
                const dy = e.clientY - startY;
                let newHeight = startHeight - dy; // si el cursor baja (dy positivo), el timeline se achica
                if (newHeight < 100) newHeight = 100; // maximo achique
                if (newHeight > window.innerHeight - 200) newHeight = window.innerHeight - 200; // maximo agrande
                timelineSection.style.height = `${newHeight}px`;
                timelineSection.classList.remove('h-64'); // remove tailwind default
            });
            
            document.addEventListener('pointerup', () => {
                isResizing = false;
                document.body.style.cursor = '';
            });
        }
        
        // 2. Custom Dropdowns
        const voices = [
            { val: "es-ES-AlvaroNeural", title: "es-ES-AlvaroNeural", sub: "Voz Masculina (España)" },
            { val: "es-ES-ElviraNeural", title: "es-ES-ElviraNeural", sub: "Voz Femenina (España)" },
            { val: "es-MX-DaliaNeural", title: "es-MX-DaliaNeural", sub: "Voz Femenina (México)" },
            { val: "es-MX-JorgeNeural", title: "es-MX-JorgeNeural", sub: "Voz Masculina (México)" },
            { val: "es-US-AlonsoNeural", title: "es-US-AlonsoNeural", sub: "Voz Masculina (US)" }
        ];
        const speeds = [
            { val: "-40%", title: "Muy lento (-40%)", sub: "Para escenas de gran detalle" },
            { val: "-20%", title: "Lento (-20%)", sub: "Para escenas complejas" },
            { val: "+0%", title: "Normal (Estándar)", sub: "Velocidad recomendada" },
            { val: "+20%", title: "Rápido (+20%)", sub: "Para escenas con poco tiempo" },
            { val: "+40%", title: "Muy rápido (+40%)", sub: "Solo para textos cortos" }
        ];
        
        function initCustomDropdown(btnId, menuId, selectId, labelId, optionsData, defaultValue) {
            const btn = document.getElementById(btnId);
            const menu = document.getElementById(menuId);
            const select = document.getElementById(selectId);
            const label = document.getElementById(labelId);
            
            if(!btn) return;

            // Render options
            menu.innerHTML = optionsData.map(opt => `
                <div class="custom-option px-4 py-2 hover:bg-white/5 cursor-pointer transition-colors flex flex-col gap-1 border-b border-white/5 last:border-0" data-val="${opt.val}">
                    <div class="flex items-center justify-between">
                        <span class="font-label-md text-on-surface ${opt.val === defaultValue ? 'text-green-500' : ''}">${opt.title}</span>
                        ${opt.val === defaultValue ? '<div class="w-1.5 h-1.5 rounded-full bg-green-500"></div>' : ''}
                    </div>
                    <span class="text-[10px] text-on-surface-variant/70">${opt.sub}</span>
                </div>
            `).join('');

            // Toggle menu
            btn.addEventListener('click', (e) => {
                e.preventDefault();
                menu.classList.toggle('hidden');
            });

            // Handle selection
            menu.querySelectorAll('.custom-option').forEach(optEl => {
                optEl.addEventListener('click', () => {
                    const val = optEl.getAttribute('data-val');
                    select.value = val;
                    label.textContent = optionsData.find(o => o.val === val).title;
                    
                    // Dispatch change event to trigger existing app logic
                    select.dispatchEvent(new Event('change'));
                    
                    // Re-render menu to update green dot
                    initCustomDropdown(btnId, menuId, selectId, labelId, optionsData, val);
                    menu.classList.add('hidden');
                });
            });

            // Initial label set
            label.textContent = optionsData.find(o => o.val === defaultValue)?.title || optionsData[0].title;
            
            // Close when clicking outside
            document.addEventListener('click', (e) => {
                if (!btn.contains(e.target) && !menu.contains(e.target)) {
                    menu.classList.add('hidden');
                }
            });
        }
        
        // Wait a bit to ensure elements exist
        setTimeout(() => {
            const vSelect = document.getElementById('voiceSelect');
            const rSelect = document.getElementById('voiceRateSelect');
            if(vSelect && rSelect){
                initCustomDropdown('voice-dropdown-btn', 'voice-dropdown-menu', 'voiceSelect', 'voice-dropdown-label', voices, vSelect.value || 'es-ES-AlvaroNeural');
                initCustomDropdown('speed-dropdown-btn', 'speed-dropdown-menu', 'voiceRateSelect', 'speed-dropdown-label', speeds, rSelect.value || '+0%');
            }
        }, 500);

        // 3. Zoom Logic
        const zoomInBtn = document.getElementById('zoom-in-btn');
        const zoomOutBtn = document.getElementById('zoom-out-btn');
        const zoomLevelText = document.getElementById('zoom-level');
        const timelineRuler = document.getElementById('timeline-ruler');
        const timelineCanvas = document.getElementById('timeline-canvas');
        
        function updateZoomUI() {
            zoomLevelText.textContent = `${Math.round((PX_PER_SEC / 10) * 100)}%`;
            if (typeof renderTimeline === 'function') {
                renderTimeline(); // Re-render blocks
                
                // Update ruler and background grid
                const bgSize = PX_PER_SEC * 10; 
                if (timelineCanvas) timelineCanvas.style.backgroundSize = `${bgSize}px 100%`;
                
                // Rebuild ruler marks based on total duration or an arbitrary long time (e.g. 3600 seconds)
                if (timelineRuler) {
                    // Keep the scrubber input!
                    const scrubberHTML = timelineRuler.querySelector('#video-scrubber')?.outerHTML || '';
                    const playheadHTML = timelineRuler.querySelector('#timeline-playhead')?.outerHTML || '';
                    
                    let newRulerHTML = scrubberHTML + playheadHTML;
                    // generate marks every 10 seconds up to 2 hours
                    for(let s=0; s<=7200; s+=10) {
                        const px = s * PX_PER_SEC;
                        newRulerHTML += `<div class="absolute top-1 pl-1 border-l border-white/20 h-4" style="left: ${px}px;">${s}s</div>`;
                    }
                    timelineRuler.innerHTML = newRulerHTML;
                }
            }
        }
        
        if (zoomInBtn && zoomOutBtn) {
            zoomInBtn.addEventListener('click', () => {
                if (PX_PER_SEC < 40) {
                    PX_PER_SEC += 5;
                    updateZoomUI();
                }
            });
            zoomOutBtn.addEventListener('click', () => {
                if (PX_PER_SEC > 5) {
                    PX_PER_SEC -= 5;
                    updateZoomUI();
                }
            });
            
            // Initial ruler setup
            setTimeout(updateZoomUI, 1000);
        }
        // --- FIN NUEVAS FUNCIONES UI ---
        """

        # Append to the end of the script part (before closing </script> tag)
        script_part = script_part.replace('</script>', js_injection + '\n</script>')

        final_html = html_part + split_marker + script_part
        with open('editor.html', 'w', encoding='utf-8') as f:
            f.write(final_html)
            
        print("UI features applied successfully.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
