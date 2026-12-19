with open('editor.html', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Update CSS for volume sliders (both video-volume-slider and fs-volume-slider with Pelismaster style)
old_vol_css = """        /* Control de volumen estilo Pelismaster (pista roja y círculo con halo) */
        #video-volume-slider {
            -webkit-appearance: none;
            appearance: none;
            height: 4px;
            border-radius: 9999px;
            background: linear-gradient(to right, #ef4444 0%, #ef4444 100%, rgba(255, 255, 255, 0.25) 100%, rgba(255, 255, 255, 0.25) 100%);
            outline: none;
            transition: background 0.05s ease;
        }

        #video-volume-slider::-webkit-slider-thumb {
            -webkit-appearance: none;
            appearance: none;
            width: 14px;
            height: 14px;
            border-radius: 50%;
            background: #ef4444;
            cursor: pointer;
            border: none;
            box-shadow: 0 0 0 4px rgba(239, 68, 68, 0.28), 0 0 8px rgba(239, 68, 68, 0.7);
            transition: transform 0.1s ease, box-shadow 0.1s ease;
        }

        #video-volume-slider::-webkit-slider-thumb:hover {
            transform: scale(1.2);
            box-shadow: 0 0 0 6px rgba(239, 68, 68, 0.38), 0 0 12px rgba(239, 68, 68, 0.9);
        }

        #video-volume-slider::-moz-range-thumb {
            width: 14px;
            height: 14px;
            border-radius: 50%;
            background: #ef4444;
            cursor: pointer;
            border: none;
            box-shadow: 0 0 0 4px rgba(239, 68, 68, 0.28), 0 0 8px rgba(239, 68, 68, 0.7);
        }

        #video-volume-slider::-moz-range-track {
            background: transparent;
            border: none;
        }"""

new_vol_css = """        /* Control de volumen estilo Pelismaster (pista roja y círculo con halo para normal y pantalla completa) */
        #video-volume-slider,
        #fs-volume-slider {
            -webkit-appearance: none;
            appearance: none;
            height: 4px;
            border-radius: 9999px;
            background: linear-gradient(to right, #ef4444 0%, #ef4444 100%, #3f3f46 100%, #3f3f46 100%);
            outline: none;
            transition: background 0.05s ease;
            cursor: pointer;
        }

        #video-volume-slider::-webkit-slider-thumb,
        #fs-volume-slider::-webkit-slider-thumb {
            -webkit-appearance: none;
            appearance: none;
            width: 14px;
            height: 14px;
            border-radius: 50%;
            background: #ef4444;
            cursor: pointer;
            border: none;
            box-shadow: 0 0 0 4px rgba(239, 68, 68, 0.3), 0 0 8px rgba(239, 68, 68, 0.7);
            transition: transform 0.1s ease, box-shadow 0.1s ease;
        }

        #video-volume-slider::-webkit-slider-thumb:hover,
        #fs-volume-slider::-webkit-slider-thumb:hover {
            transform: scale(1.2);
            box-shadow: 0 0 0 6px rgba(239, 68, 68, 0.4), 0 0 12px rgba(239, 68, 68, 0.9);
        }

        #video-volume-slider::-moz-range-thumb,
        #fs-volume-slider::-moz-range-thumb {
            width: 14px;
            height: 14px;
            border-radius: 50%;
            background: #ef4444;
            cursor: pointer;
            border: none;
            box-shadow: 0 0 0 4px rgba(239, 68, 68, 0.3), 0 0 8px rgba(239, 68, 68, 0.7);
        }

        #video-volume-slider::-moz-range-track,
        #fs-volume-slider::-moz-range-track {
            background: transparent;
            border: none;
        }"""

assert old_vol_css in content, "old_vol_css not found"
content = content.replace(old_vol_css, new_vol_css, 1)

# 2. Update Fullscreen Controls Bar (much higher up and play centered)
old_fs_bar = """                    <!-- BARRA DE REPRODUCTOR EN PANTALLA COMPLETA -->
                    <!-- Orden requerido: VOLUMEN, ATRAS, PLAY, ADELANTE, PANTALLA COMPLETA -->
                    <div id="fullscreen-controls-bar"
                        class="hidden absolute bottom-0 left-0 right-0 z-50 px-4 py-4 sm:py-6 bg-gradient-to-t from-black/95 via-black/75 to-transparent flex items-center justify-center gap-4 sm:gap-7 pointer-events-auto transition-opacity duration-300">
                        
                        <!-- 1. VOLUMEN -->
                        <div class="flex items-center gap-2">
                            <button id="fs-volume-btn" class="w-9 h-9 sm:w-10 sm:h-10 rounded-full flex items-center justify-center text-white/90 hover:text-white hover:bg-white/10 transition-colors" title="Silenciar / Activar sonido">
                                <span class="material-symbols-outlined text-[22px] sm:text-[24px]" id="fs-volume-icon">volume_up</span>
                            </button>
                            <input type="range" id="fs-volume-slider" min="0" max="1" step="0.05" value="1"
                                class="w-[44px] cursor-pointer" style="width: 44px; max-width: 44px; min-width: 44px;" title="Control de volumen">
                        </div>

                        <!-- 2. ATRÁS -->
                        <button id="fs-prev-btn" class="w-9 h-9 sm:w-10 sm:h-10 rounded-full flex items-center justify-center text-white/90 hover:text-white hover:bg-white/10 transition-colors" title="Retroceder 5s">
                            <span class="material-symbols-outlined text-[24px] sm:text-[26px]">skip_previous</span>
                        </button>

                        <!-- 3. PLAY -->
                        <button id="fs-play-btn" class="w-12 h-12 sm:w-14 sm:h-14 rounded-full flex items-center justify-center bg-red-600 text-white hover:bg-red-700 transition-colors shadow-lg shadow-red-600/30" title="Reproducir / Pausar">
                            <span class="material-symbols-outlined text-[28px] sm:text-[34px]" id="fs-play-icon" style="font-variation-settings: 'FILL' 1;">play_arrow</span>
                        </button>

                        <!-- 4. ADELANTE -->
                        <button id="fs-next-btn" class="w-9 h-9 sm:w-10 sm:h-10 rounded-full flex items-center justify-center text-white/90 hover:text-white hover:bg-white/10 transition-colors" title="Avanzar 5s">
                            <span class="material-symbols-outlined text-[24px] sm:text-[26px]">skip_next</span>
                        </button>

                        <!-- 5. PANTALLA COMPLETA (SALIR) -->
                        <button id="fs-fullscreen-btn" class="w-9 h-9 sm:w-10 sm:h-10 rounded-full flex items-center justify-center text-white/90 hover:text-white hover:bg-white/10 transition-colors" title="Salir de pantalla completa">
                            <span class="material-symbols-outlined text-[22px] sm:text-[24px]">fullscreen_exit</span>
                        </button>
                    </div>"""

new_fs_bar = """                    <!-- BARRA DE REPRODUCTOR EN PANTALLA COMPLETA (ELEVADA Y CON PLAY CENTRADO) -->
                    <div id="fullscreen-controls-bar"
                        class="hidden absolute bottom-12 sm:bottom-16 md:bottom-20 left-4 right-4 sm:left-auto sm:right-auto sm:w-[92%] sm:max-w-xl sm:left-1/2 sm:-translate-x-1/2 z-50 px-5 sm:px-6 py-3 sm:py-3.5 flex items-center justify-between pointer-events-auto transition-opacity duration-300 bg-black/75 backdrop-blur-xl rounded-2xl border border-white/15 shadow-[0_10px_35px_rgba(0,0,0,0.8)]">
                        
                        <!-- Lado izquierdo: VOLUMEN estilo Pelismaster -->
                        <div class="flex items-center gap-1.5 sm:gap-2 flex-1 justify-start">
                            <button id="fs-volume-btn" class="w-8 h-8 sm:w-9 sm:h-9 rounded-full flex items-center justify-center text-white/90 hover:text-white hover:bg-white/10 transition-colors" title="Silenciar / Activar sonido">
                                <span class="material-symbols-outlined text-[20px] sm:text-[22px]" id="fs-volume-icon">volume_up</span>
                            </button>
                            <input type="range" id="fs-volume-slider" min="0" max="1" step="0.05" value="1"
                                class="w-14 sm:w-24 cursor-pointer" title="Control de volumen">
                        </div>

                        <!-- Centro: ATRÁS - PLAY (CENTRAL) - ADELANTE -->
                        <div class="flex items-center justify-center gap-3 sm:gap-5 flex-shrink-0">
                            <button id="fs-prev-btn" class="w-8 h-8 sm:w-10 sm:h-10 rounded-full flex items-center justify-center text-white/90 hover:text-white hover:bg-white/10 transition-colors active:scale-95" title="Retroceder 5s">
                                <span class="material-symbols-outlined text-[22px] sm:text-[26px]">skip_previous</span>
                            </button>

                            <button id="fs-play-btn" class="w-11 h-11 sm:w-13 sm:h-13 rounded-full flex items-center justify-center bg-red-600 text-white hover:bg-red-700 transition-colors shadow-lg shadow-red-600/40 active:scale-95" title="Reproducir / Pausar">
                                <span class="material-symbols-outlined text-[26px] sm:text-[32px]" id="fs-play-icon" style="font-variation-settings: 'FILL' 1;">play_arrow</span>
                            </button>

                            <button id="fs-next-btn" class="w-8 h-8 sm:w-10 sm:h-10 rounded-full flex items-center justify-center text-white/90 hover:text-white hover:bg-white/10 transition-colors active:scale-95" title="Avanzar 5s">
                                <span class="material-symbols-outlined text-[22px] sm:text-[26px]">skip_next</span>
                            </button>
                        </div>

                        <!-- Lado derecho: PANTALLA COMPLETA (SALIR) -->
                        <div class="flex items-center justify-end flex-1">
                            <button id="fs-fullscreen-btn" class="w-8 h-8 sm:w-9 sm:h-9 rounded-full flex items-center justify-center text-white/90 hover:text-white hover:bg-white/10 transition-colors" title="Salir de pantalla completa">
                                <span class="material-symbols-outlined text-[20px] sm:text-[22px]">fullscreen_exit</span>
                            </button>
                        </div>
                    </div>"""

assert old_fs_bar in content, "old_fs_bar not found"
content = content.replace(old_fs_bar, new_fs_bar, 1)

# 3. Add Rehacer (Redo) and Borrar (Delete selected block next to Fullscreen button)
old_toolbar_row2 = """                    <!-- Fila 2: En vista vertical de celular debajo con separadores | En PC a la derecha en la misma fila -->
                    <div class="flex items-center justify-around md:justify-end gap-3 sm:gap-4 w-full md:w-auto pt-2 md:pt-0 border-t border-white/5 md:border-t-0 md:border-l md:border-white/5 md:pl-4">
                        <!-- Deshacer -->
                        <button
                            class="w-8 h-8 rounded flex items-center justify-center text-on-surface-variant hover:bg-surface-variant hover:text-on-surface transition-colors"
                            id="undo-btn" title="Deshacer (Ctrl + Z)">
                            <span class="material-symbols-outlined text-[18px]">undo</span>
                        </button>
                        <div class="h-4 w-px bg-white/10"></div>
                        <!-- Zoom -->
                        <div class="flex items-center gap-1 sm:gap-2">
                            <button
                                class="w-8 h-8 rounded flex items-center justify-center text-on-surface-variant hover:bg-surface-variant hover:text-on-surface transition-colors"
                                id="zoom-out-btn" title="Alejar zoom">
                                <span class="material-symbols-outlined text-[18px]">zoom_out</span>
                            </button>
                            <span class="text-xs text-red-500 font-mono font-bold w-12 text-center" id="zoom-level">150%</span>
                            <button
                                class="w-8 h-8 rounded flex items-center justify-center text-on-surface-variant hover:bg-surface-variant hover:text-on-surface transition-colors"
                                id="zoom-in-btn" title="Acercar zoom">
                                <span class="material-symbols-outlined text-[18px]">zoom_in</span>
                            </button>
                        </div>
                        <div class="h-4 w-px bg-white/10"></div>
                        <!-- Pantalla Completa -->
                        <button
                            class="w-8 h-8 rounded flex items-center justify-center text-on-surface-variant hover:bg-surface-variant hover:text-on-surface transition-colors"
                            id="video-fullscreen-btn" title="Pantalla completa">
                            <span class="material-symbols-outlined text-[20px]">fullscreen</span>
                        </button>
                    </div>"""

new_toolbar_row2 = """                    <!-- Fila 2: En vista vertical de celular debajo con separadores | En PC a la derecha en la misma fila -->
                    <div class="flex items-center justify-around md:justify-end gap-2 sm:gap-3 w-full md:w-auto pt-2 md:pt-0 border-t border-white/5 md:border-t-0 md:border-l md:border-white/5 md:pl-3">
                        <!-- Deshacer (Undo) -->
                        <button
                            class="w-8 h-8 rounded flex items-center justify-center text-on-surface-variant hover:bg-surface-variant hover:text-on-surface transition-colors active:scale-95"
                            id="undo-btn" title="Deshacer (Ctrl + Z)">
                            <span class="material-symbols-outlined text-[18px]">undo</span>
                        </button>
                        <!-- Rehacer (Redo) -->
                        <button
                            class="w-8 h-8 rounded flex items-center justify-center text-on-surface-variant hover:bg-surface-variant hover:text-on-surface transition-colors active:scale-95"
                            id="redo-btn" title="Rehacer (Ctrl + Y)">
                            <span class="material-symbols-outlined text-[18px]">redo</span>
                        </button>
                        <div class="h-4 w-px bg-white/10"></div>
                        <!-- Zoom -->
                        <div class="flex items-center gap-1 sm:gap-2">
                            <button
                                class="w-8 h-8 rounded flex items-center justify-center text-on-surface-variant hover:bg-surface-variant hover:text-on-surface transition-colors"
                                id="zoom-out-btn" title="Alejar zoom">
                                <span class="material-symbols-outlined text-[18px]">zoom_out</span>
                            </button>
                            <span class="text-xs text-red-500 font-mono font-bold w-12 text-center" id="zoom-level">150%</span>
                            <button
                                class="w-8 h-8 rounded flex items-center justify-center text-on-surface-variant hover:bg-surface-variant hover:text-on-surface transition-colors"
                                id="zoom-in-btn" title="Acercar zoom">
                                <span class="material-symbols-outlined text-[18px]">zoom_in</span>
                            </button>
                        </div>
                        <div class="h-4 w-px bg-white/10"></div>
                        <!-- Botón Borrar bloque seleccionado (icono tacho de basura junto a pantalla completa) -->
                        <button
                            class="w-8 h-8 rounded flex items-center justify-center text-on-surface-variant hover:text-red-400 hover:bg-red-500/10 transition-colors active:scale-95"
                            id="timeline-delete-btn" title="Eliminar bloque seleccionado (Supr)">
                            <span class="material-symbols-outlined text-[19px]">delete</span>
                        </button>
                        <!-- Pantalla Completa -->
                        <button
                            class="w-8 h-8 rounded flex items-center justify-center text-on-surface-variant hover:bg-surface-variant hover:text-on-surface transition-colors"
                            id="video-fullscreen-btn" title="Pantalla completa">
                            <span class="material-symbols-outlined text-[20px]">fullscreen</span>
                        </button>
                    </div>"""

assert old_toolbar_row2 in content, "old_toolbar_row2 not found"
content = content.replace(old_toolbar_row2, new_toolbar_row2, 1)

# 4. Center Audio Names in Dropdown and in Audio Blocks
old_dropdown_btn = """                            <button
                                class="w-full bg-[#1a1b1e] border border-white/10 rounded-lg px-4 py-3 text-left flex items-center justify-between hover:bg-white/5 transition-colors focus:outline-none focus:border-primary"
                                id="voice-dropdown-btn">
                                <span class="font-label-md text-on-surface truncate" id="voice-dropdown-label">Álvaro -
                                    Voz Masculina (España)</span>
                                <span
                                    class="material-symbols-outlined text-on-surface-variant text-[18px]">expand_more</span>
                            </button>"""

new_dropdown_btn = """                            <button
                                class="w-full bg-[#1a1b1e] border border-white/10 rounded-lg px-4 py-3 flex items-center justify-between hover:bg-white/5 transition-colors focus:outline-none focus:border-primary"
                                id="voice-dropdown-btn">
                                <span class="font-label-md text-on-surface truncate text-center flex-1 font-semibold" id="voice-dropdown-label">Álvaro</span>
                                <span
                                    class="material-symbols-outlined text-on-surface-variant text-[18px] ml-1 shrink-0">expand_more</span>
                            </button>"""

assert old_dropdown_btn in content, "old_dropdown_btn not found"
content = content.replace(old_dropdown_btn, new_dropdown_btn, 1)

# Center titles in renderMenuOptions
old_render_options = """                function renderMenuOptions(currentVal) {
                    menu.innerHTML = optionsData.map(opt => `
                        <div class="custom-option px-4 py-2 hover:bg-white/5 cursor-pointer transition-colors flex flex-col gap-1 border-b border-white/5 last:border-0" data-val="${opt.val}">
                            <div class="flex items-center justify-between">
                                <span class="font-label-md text-on-surface ${opt.val === currentVal ? 'text-green-500' : ''}">${opt.title}</span>
                                ${opt.val === currentVal ? '<div class="w-1.5 h-1.5 rounded-full bg-green-500"></div>' : ''}
                            </div>
                            <span class="text-[10px] text-on-surface-variant/70">${opt.sub}</span>
                        </div>
                    `).join('');
                }"""

new_render_options = """                function renderMenuOptions(currentVal) {
                    menu.innerHTML = optionsData.map(opt => `
                        <div class="custom-option px-4 py-2.5 hover:bg-white/5 cursor-pointer transition-colors flex flex-col items-center justify-center gap-0.5 border-b border-white/5 last:border-0 text-center" data-val="${opt.val}">
                            <div class="flex items-center justify-center gap-2 w-full text-center">
                                <span class="font-label-md text-on-surface font-semibold text-center ${opt.val === currentVal ? 'text-green-500' : ''}">${opt.title}</span>
                                ${opt.val === currentVal ? '<div class="w-1.5 h-1.5 rounded-full bg-green-500 shrink-0"></div>' : ''}
                            </div>
                            <span class="text-[10px] text-on-surface-variant/70 text-center">${opt.sub}</span>
                        </div>
                    `).join('');
                }"""

assert old_render_options in content, "old_render_options not found"
content = content.replace(old_render_options, new_render_options, 1)

# Center audio text/name in audio blocks
old_audio_block_html = """                    el.innerHTML = `
                                    <div class="resize-handle-left"></div>
                                    <span class="${textSpanClass}">${b.text || ''}</span>
                                    <div class="resize-handle-right"></div>
                                `;"""

new_audio_block_html = """                    const displayName = (b.text && b.text.trim()) ? b.text : (VOICE_CLEAN_NAMES[b.voice] || 'Audio');
                    el.innerHTML = `
                                    <div class="resize-handle-left"></div>
                                    <span class="${textSpanClass} text-center w-full block truncate px-1">${displayName}</span>
                                    <div class="resize-handle-right"></div>
                                `;"""

assert old_audio_block_html in content, "old_audio_block_html not found"
content = content.replace(old_audio_block_html, new_audio_block_html, 1)

# 5. Fix Undo / Redo engine (capturing pre-move, pre-resize states, wiring timeline-delete-btn and redo-btn)
old_resize_interact = """                        onstart: function (event) {
                            isInteractingBlock = true;
                            const target = event.target;
                            const blockId = parseInt(target.getAttribute('data-id'));
                            const block = blocks.find(x => x.id === blockId);
                            if (block) {
                                originalDuration = block.end - block.start;
                                originalStart = block.start;
                                originalEnd = block.end;
                            }
                            selectBlock(blockId, true);
                            target.classList.remove('transition-all');
                        },"""

new_resize_interact = """                        onstart: function (event) {
                            isInteractingBlock = true;
                            window._preResizeSnapshot = JSON.stringify(blocks);
                            const target = event.target;
                            const blockId = parseInt(target.getAttribute('data-id'));
                            const block = blocks.find(x => x.id === blockId);
                            if (block) {
                                originalDuration = block.end - block.start;
                                originalStart = block.start;
                                originalEnd = block.end;
                            }
                            selectBlock(blockId, true);
                            target.classList.remove('transition-all');
                        },"""

assert old_resize_interact in content, "old_resize_interact not found"
content = content.replace(old_resize_interact, new_resize_interact, 1)

old_resize_onend = """                        onend: function (event) {
                            isInteractingBlock = false;
                            const target = event.target;
                            const blockId = parseInt(target.getAttribute('data-id'));
                            const block = blocks.find(x => x.id === blockId);
                            if (block) {
                                const tempStart = target.getAttribute('data-temp-start');
                                const tempEnd = target.getAttribute('data-temp-end');
                                if (tempStart !== null && tempEnd !== null) {
                                    block.start = parseFloat(parseFloat(tempStart).toFixed(2));
                                    block.end = parseFloat(parseFloat(tempEnd).toFixed(2));
                                }
                            }

                            target.style.transform = '';
                            target.style.opacity = '1';
                            target.style.zIndex = '';
                            target.classList.add('transition-all');

                            saveState();
                            persistData();
                            renderTimeline();
                            preloadAudioPool();
                        }"""

new_resize_onend = """                        onend: function (event) {
                            isInteractingBlock = false;
                            const target = event.target;
                            const blockId = parseInt(target.getAttribute('data-id'));
                            const block = blocks.find(x => x.id === blockId);
                            let changed = false;
                            if (block) {
                                const tempStart = target.getAttribute('data-temp-start');
                                const tempEnd = target.getAttribute('data-temp-end');
                                if (tempStart !== null && tempEnd !== null) {
                                    const newS = parseFloat(parseFloat(tempStart).toFixed(2));
                                    const newE = parseFloat(parseFloat(tempEnd).toFixed(2));
                                    if (newS !== originalStart || newE !== originalEnd) {
                                        changed = true;
                                        if (window._preResizeSnapshot) {
                                            undoStack.push(window._preResizeSnapshot);
                                            redoStack = [];
                                            if (undoStack.length > 50) undoStack.shift();
                                        }
                                        block.start = newS;
                                        block.end = newE;
                                    }
                                }
                            }
                            window._preResizeSnapshot = null;

                            target.style.transform = '';
                            target.style.opacity = '1';
                            target.style.zIndex = '';
                            target.classList.add('transition-all');

                            if (changed) persistData();
                            renderTimeline();
                            preloadAudioPool();
                        }"""

assert old_resize_onend in content, "old_resize_onend not found"
content = content.replace(old_resize_onend, new_resize_onend, 1)

old_drag_onstart = """                        onstart: function (event) {
                            isInteractingBlock = true;
                            const target = event.target;
                            const blockId = parseInt(target.getAttribute('data-id'));

                            selectBlock(blockId, true); // Selección en vivo sin destruir DOM

                            target.classList.remove('transition-all');
                            target.style.opacity = '0.8';
                            target.style.zIndex = '100';
                        },"""

new_drag_onstart = """                        onstart: function (event) {
                            isInteractingBlock = true;
                            window._preDragSnapshot = JSON.stringify(blocks);
                            const target = event.target;
                            const blockId = parseInt(target.getAttribute('data-id'));

                            selectBlock(blockId, true); // Selección en vivo sin destruir DOM

                            target.classList.remove('transition-all');
                            target.style.opacity = '0.8';
                            target.style.zIndex = '100';
                        },"""

assert old_drag_onstart in content, "old_drag_onstart not found"
content = content.replace(old_drag_onstart, new_drag_onstart, 1)

old_drag_onend = """                        onend: function (event) {
                            isInteractingBlock = false;
                            const target = event.target;
                            const blockId = parseInt(target.getAttribute('data-id'));
                            const block = blocks.find(x => x.id === blockId);
                            if (!block) return;

                            // 1. Obtener la posición proyectada final pre-ajustada por los límites rígidos
                            let x = parseFloat(target.getAttribute('data-x')) || 0;
                            let duration = block.end - block.start;
                            let projectedStart = block.start + (x / PX_PER_SEC);

                            const constrained = getConstrainedPosition(projectedStart, duration, blockId);
                            let finalStart = constrained.start;
                            let finalEnd = constrained.end;

                            // 2. Comprobar si hubo un movimiento real antes de guardar el estado (Evita disparos en falso)
                            const moved = Math.abs(finalStart - block.start) > 0.01;

                            block.start = parseFloat(finalStart.toFixed(2));
                            block.end = parseFloat(finalEnd.toFixed(2));

                            target.style.transform = '';
                            target.setAttribute('data-x', '0');
                            target.setAttribute('data-y', '0');
                            target.style.opacity = '1';
                            target.style.zIndex = '';
                            target.classList.add('transition-all');

                            if (moved) {
                                saveState();
                                persistData();
                            }
                            renderTimeline();
                            preloadAudioPool();
                        }"""

new_drag_onend = """                        onend: function (event) {
                            isInteractingBlock = false;
                            const target = event.target;
                            const blockId = parseInt(target.getAttribute('data-id'));
                            const block = blocks.find(x => x.id === blockId);
                            if (!block) return;

                            // 1. Obtener la posición proyectada final pre-ajustada por los límites rígidos
                            let x = parseFloat(target.getAttribute('data-x')) || 0;
                            let duration = block.end - block.start;
                            let projectedStart = block.start + (x / PX_PER_SEC);

                            const constrained = getConstrainedPosition(projectedStart, duration, blockId);
                            let finalStart = constrained.start;
                            let finalEnd = constrained.end;

                            // 2. Comprobar si hubo un movimiento real antes de guardar el estado
                            const moved = Math.abs(finalStart - block.start) > 0.01;

                            if (moved && window._preDragSnapshot) {
                                undoStack.push(window._preDragSnapshot);
                                redoStack = [];
                                if (undoStack.length > 50) undoStack.shift();
                            }
                            window._preDragSnapshot = null;

                            block.start = parseFloat(finalStart.toFixed(2));
                            block.end = parseFloat(finalEnd.toFixed(2));

                            target.style.transform = '';
                            target.setAttribute('data-x', '0');
                            target.setAttribute('data-y', '0');
                            target.style.opacity = '1';
                            target.style.zIndex = '';
                            target.classList.add('transition-all');

                            if (moved) {
                                persistData();
                            }
                            renderTimeline();
                            preloadAudioPool();
                        }"""

assert old_drag_onend in content, "old_drag_onend not found"
content = content.replace(old_drag_onend, new_drag_onend, 1)

# 6. Wire redo-btn and timeline-delete-btn in script, and update volume tracking
old_vol_listeners = """            const videoVolumeSlider = document.getElementById('video-volume-slider');
            const undoBtn = document.getElementById('undo-btn');
            let masterVolume = 1.0;

            function updateVolumeSliderTrack(val) {
                if (!videoVolumeSlider) return;
                const pct = Math.round(Math.max(0, Math.min(1, val)) * 100);
                videoVolumeSlider.style.background = `linear-gradient(to right, #ef4444 0%, #ef4444 ${pct}%, rgba(255, 255, 255, 0.25) ${pct}%, rgba(255, 255, 255, 0.25) 100%)`;
            }

            if (videoVolumeSlider) {
                updateVolumeSliderTrack(masterVolume);
                videoVolumeSlider.addEventListener('input', (e) => {
                    const val = parseFloat(e.target.value);
                    masterVolume = val;
                    updateVolumeSliderTrack(val);
                    if (val === 0) {
                        mainVideo.muted = true;
                        videoVolumeIcon.textContent = 'volume_off';
                    } else {
                        mainVideo.muted = false;
                        mainVideo.volume = val * 0.4;
                        videoVolumeIcon.textContent = val < 0.5 ? 'volume_down' : 'volume_up';
                    }
                    audioPool.forEach(a => {
                        a.volume = val;
                    });
                });
            }"""

new_vol_listeners = """            const videoVolumeSlider = document.getElementById('video-volume-slider');
            const undoBtn = document.getElementById('undo-btn');
            const redoBtn = document.getElementById('redo-btn');
            const timelineDeleteBtn = document.getElementById('timeline-delete-btn');
            let masterVolume = 1.0;

            function updateVolumeSliderTrack(val) {
                const pct = Math.round(Math.max(0, Math.min(1, val)) * 100);
                const bg = `linear-gradient(to right, #ef4444 0%, #ef4444 ${pct}%, #3f3f46 ${pct}%, #3f3f46 100%)`;
                if (videoVolumeSlider) {
                    videoVolumeSlider.value = val;
                    videoVolumeSlider.style.background = bg;
                }
                const fsSlider = document.getElementById('fs-volume-slider');
                if (fsSlider) {
                    fsSlider.value = val;
                    fsSlider.style.background = bg;
                }
            }

            if (videoVolumeSlider) {
                updateVolumeSliderTrack(masterVolume);
                videoVolumeSlider.addEventListener('input', (e) => {
                    const val = parseFloat(e.target.value);
                    masterVolume = val;
                    updateVolumeSliderTrack(val);
                    if (val === 0) {
                        mainVideo.muted = true;
                        videoVolumeIcon.textContent = 'volume_off';
                    } else {
                        mainVideo.muted = false;
                        mainVideo.volume = val * 0.4;
                        videoVolumeIcon.textContent = val < 0.5 ? 'volume_down' : 'volume_up';
                    }
                    audioPool.forEach(a => {
                        a.volume = val;
                    });
                });
            }

            if (undoBtn) {
                undoBtn.addEventListener('click', () => {
                    performUndo();
                });
            }

            if (redoBtn) {
                redoBtn.addEventListener('click', () => {
                    performRedo();
                });
            }

            if (timelineDeleteBtn) {
                timelineDeleteBtn.addEventListener('click', () => {
                    if (activeBlockId === null) {
                        showToast('Selecciona un bloque para eliminar', 'warn');
                        return;
                    }
                    eliminarBloqueActivo();
                });
            }"""

assert old_vol_listeners in content, "old_vol_listeners not found"
content = content.replace(old_vol_listeners, new_vol_listeners, 1)

# Also update fs-volume-slider input listener to synchronize with videoVolumeSlider and updateVolumeSliderTrack
old_fs_vol_script = """            fsVolumeSlider?.addEventListener('input', (e) => {
                const val = parseFloat(e.target.value);
                mainVideo.volume = val * 0.4;
                mainVideo.muted = (val === 0);
                fsVolumeIcon.textContent = val === 0 ? 'volume_off' : (val < 0.5 ? 'volume_down' : 'volume_up');
                if (videoVolumeSlider) videoVolumeSlider.value = val;
                if (videoVolumeIcon) videoVolumeIcon.textContent = fsVolumeIcon.textContent;
                audioPool.forEach(a => a.volume = val);
            });"""

new_fs_vol_script = """            fsVolumeSlider?.addEventListener('input', (e) => {
                const val = parseFloat(e.target.value);
                masterVolume = val;
                mainVideo.volume = val * 0.4;
                mainVideo.muted = (val === 0);
                const ic = val === 0 ? 'volume_off' : (val < 0.5 ? 'volume_down' : 'volume_up');
                if (fsVolumeIcon) fsVolumeIcon.textContent = ic;
                if (videoVolumeIcon) videoVolumeIcon.textContent = ic;
                updateVolumeSliderTrack(val);
                audioPool.forEach(a => a.volume = val);
            });"""

assert old_fs_vol_script in content, "old_fs_vol_script not found"
content = content.replace(old_fs_vol_script, new_fs_vol_script, 1)

# Add Ctrl+Y shortcut for Redo in keydown listener
old_keydown = """                if (e.ctrlKey && e.code === 'KeyZ') { e.preventDefault(); performUndo(); return; }"""
new_keydown = """                if (e.ctrlKey && (e.code === 'KeyY' || (e.shiftKey && e.code === 'KeyZ'))) { e.preventDefault(); performRedo(); return; }
                if (e.ctrlKey && e.code === 'KeyZ') { e.preventDefault(); performUndo(); return; }
                if (e.code === 'Delete' && activeBlockId !== null) { e.preventDefault(); eliminarBloqueActivo(); return; }"""

assert old_keydown in content, "old_keydown not found"
content = content.replace(old_keydown, new_keydown, 1)

with open('editor.html', 'w', encoding='utf-8', newline='') as f:
    f.write(content)
print("Updated editor.html successfully with Undo/Redo/Delete/Centered names/Pelismaster volume/Fullscreen")

