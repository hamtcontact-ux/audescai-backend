from bs4 import BeautifulSoup
import re

def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            content = f.read()

        split_marker = '<!-- Rendering Overlay -->'
        html_part, script_part = content.split(split_marker, 1)

        soup = BeautifulSoup(html_part, 'html.parser')

        body = soup.body
        body['class'] = "bg-background text-on-surface font-body-md h-screen overflow-hidden flex flex-row"

        # Locate core components
        header = soup.find('header')
        main_workspace = soup.find('main')
        video_section = main_workspace.find('section')
        sidebar = soup.find('aside', id='editSidebar')
        # The timeline section is after main
        timeline_section = main_workspace.find_next_sibling('section')

        # 1. New Left Container
        left_group = soup.new_tag('div', **{'class': 'flex-1 flex flex-col min-w-0 h-full overflow-hidden'})
        
        # Make header thinner
        header['class'] = [c.replace('h-16', 'h-12').replace('px-lg', 'px-3') for c in header['class']]

        # 2. Extract pieces
        header.extract()
        video_section.extract()
        sidebar.extract()
        timeline_section.extract()
        main_workspace.extract()

        new_main = soup.new_tag('main', **{'class': 'flex-1 flex flex-col min-h-0 overflow-hidden'})
        
        # 3. Refactor Video Section (Extract old controls)
        # Inside video_section, the first div is the video canvas, the second is controls
        video_canvas = video_section.find('div', recursive=False)
        old_controls = video_section.find('div', class_=re.compile('h-16 bg-surface-container'))
        if old_controls:
            old_controls.extract()
        
        # Extract timecode
        timecode = video_canvas.find('span', id='video-timecode')
        if timecode and timecode.parent:
            tc_parent = timecode.parent
            tc_parent['class'] = "absolute top-3 left-3 z-10 font-mono text-sm font-semibold text-white bg-black/60 px-2 py-0.5 rounded flex items-center gap-2"
            timecode['id'] = 'video-timecode-top'
        
        # Rebuild new controls
        controls_bar = soup.new_tag('div', **{'class': 'h-12 bg-surface-container border-y border-white/5 flex items-center px-4 gap-4 shrink-0'})
        
        # Left: Nuevo Bloque
        controls_left = soup.new_tag('div', **{'class': 'flex items-center shrink-0 border-r border-white/5 pr-4'})
        add_btn = soup.new_tag('button', id="add-block-btn", **{'class': 'px-4 py-1.5 rounded-md bg-red-600 hover:bg-red-700 text-white font-semibold text-sm transition-colors flex items-center justify-center gap-2'})
        add_btn.append(soup.new_tag('span', **{'class': 'material-symbols-outlined text-[16px]'}))
        add_btn.span.string = "add"
        add_btn.append("Nuevo Bloque")
        controls_left.append(add_btn)

        # Center: Playback
        controls_center = soup.new_tag('div', **{'class': 'flex-1 flex items-center gap-4'})
        # Prev
        prev_btn = soup.new_tag('button', id="video-prev-btn", **{'class': 'w-8 h-8 rounded-full flex items-center justify-center text-on-surface-variant hover:text-on-surface hover:bg-surface-variant transition-colors'})
        prev_btn.append(soup.new_tag('span', **{'class': 'material-symbols-outlined text-[20px]'}))
        prev_btn.span.string = "skip_previous"
        controls_center.append(prev_btn)
        
        # Play
        play_btn = soup.new_tag('button', id="video-play-btn", **{'class': 'w-10 h-10 rounded-full flex items-center justify-center bg-red-600 text-white hover:bg-red-700 transition-colors shadow-lg shadow-red-600/20'})
        play_btn.append(soup.new_tag('span', id="video-play-icon", **{'class': 'material-symbols-outlined text-[24px]', 'style': "font-variation-settings: 'FILL' 1;"}))
        play_btn.span.string = "play_arrow"
        controls_center.append(play_btn)
        
        # Next
        next_btn = soup.new_tag('button', id="video-next-btn", **{'class': 'w-8 h-8 rounded-full flex items-center justify-center text-on-surface-variant hover:text-on-surface hover:bg-surface-variant transition-colors'})
        next_btn.append(soup.new_tag('span', **{'class': 'material-symbols-outlined text-[20px]'}))
        next_btn.span.string = "skip_next"
        controls_center.append(next_btn)

        # Vol
        vol_btn = soup.new_tag('button', id="video-volume-btn", **{'class': 'w-8 h-8 rounded-full flex items-center justify-center text-on-surface-variant hover:text-on-surface hover:bg-surface-variant transition-colors'})
        vol_btn.append(soup.new_tag('span', id="video-volume-icon", **{'class': 'material-symbols-outlined text-[20px]'}))
        vol_btn.span.string = "volume_up"
        controls_center.append(vol_btn)

        # Time
        time_display = soup.new_tag('div', id="video-timecode", **{'class': 'font-mono text-sm font-semibold text-on-surface ml-2'})
        time_display.string = "00:00.00 / 00:00.00"
        controls_center.append(time_display)

        # Right: Zoom + Fullscreen
        controls_right = soup.new_tag('div', **{'class': 'flex items-center gap-2 shrink-0 border-l border-white/5 pl-4'})
        
        zout_btn = soup.new_tag('button', id="zoom-out-btn", **{'class': 'w-8 h-8 rounded flex items-center justify-center text-on-surface-variant hover:bg-surface-variant hover:text-on-surface transition-colors'})
        zout_btn.append(soup.new_tag('span', **{'class': 'material-symbols-outlined text-[18px]'}))
        zout_btn.span.string = "zoom_out"
        controls_right.append(zout_btn)

        z_level = soup.new_tag('span', id="zoom-level", **{'class': 'text-xs text-primary font-mono w-10 text-center'})
        z_level.string = "80%"
        controls_right.append(z_level)

        zin_btn = soup.new_tag('button', id="zoom-in-btn", **{'class': 'w-8 h-8 rounded flex items-center justify-center text-on-surface-variant hover:bg-surface-variant hover:text-on-surface transition-colors'})
        zin_btn.append(soup.new_tag('span', **{'class': 'material-symbols-outlined text-[18px]'}))
        zin_btn.span.string = "zoom_in"
        controls_right.append(zin_btn)

        controls_right.append(soup.new_tag('div', **{'class': 'h-4 w-px bg-white/10 mx-2'}))

        fs_btn = soup.new_tag('button', id="video-fullscreen-btn", **{'class': 'w-8 h-8 rounded flex items-center justify-center text-on-surface-variant hover:bg-surface-variant hover:text-on-surface transition-colors'})
        fs_btn.append(soup.new_tag('span', **{'class': 'material-symbols-outlined text-[20px]'}))
        fs_btn.span.string = "fullscreen"
        controls_right.append(fs_btn)

        controls_bar.append(controls_left)
        controls_bar.append(controls_center)
        controls_bar.append(controls_right)

        video_section.append(controls_bar)
        
        # 4. Extract old timeline toolbar/scrubber from timeline_section and put Scrubber on ruler
        timeline_toolbar = timeline_section.find('div', class_=re.compile('h-10 bg-surface'))
        if timeline_toolbar:
            timeline_toolbar.extract()
            
        ruler = timeline_section.find('div', id='timeline-ruler')
        if ruler:
            scrubber = soup.new_tag('input', id="video-scrubber", type="range", min="0", max="100", step="0.001", value="0", **{
                'class': 'absolute inset-x-0 bottom-0 w-full appearance-none bg-transparent z-40 cursor-pointer',
                'style': 'height: 4px; outline: none; margin-bottom: -2px;'
            })
            ruler.append(scrubber)
            
        # Add a nice gradient fade out for timeline
        # Find the track canvas
        timeline_canvas = timeline_section.find('div', id='timeline-canvas')
        if timeline_canvas:
            timeline_canvas['class'] = "flex-1 overflow-x-auto overflow-y-hidden relative bg-surface-container-low"
            # Replace inline grid style with tailwind standard if needed, or keep it

        # Assemble Left Group
        new_main.append(video_section)
        new_main.append(timeline_section)
        
        left_group.append(header)
        left_group.append(new_main)

        # 5. Right Sidebar
        sidebar['class'] = "w-[300px] border-l border-white/5 bg-surface flex flex-col shrink-0 overflow-y-auto h-full z-50"
        
        # Assemble Body
        body.append(left_group)
        body.append(sidebar)

        final_html = str(soup) + split_marker + script_part
        with open('editor.html', 'w', encoding='utf-8') as f:
            f.write(final_html)

        print("Layout reconstructed successfully.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
