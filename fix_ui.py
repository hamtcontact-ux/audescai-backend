from bs4 import BeautifulSoup

def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            content = f.read()

        split_marker = '<!-- Rendering Overlay -->'
        html_part, script_part = content.split(split_marker, 1)

        soup = BeautifulSoup(html_part, 'html.parser')

        # 1. Fix Timecode IDs
        top_timecode = soup.find(id='video-timecode-top')
        if top_timecode:
            top_timecode['id'] = 'video-timecode'
            
        bottom_timecode = soup.find('div', id='video-timecode')
        if bottom_timecode and bottom_timecode.parent.get('class') and 'flex-1' in bottom_timecode.parent.get('class'):
            # This is the one in the controls bar
            bottom_timecode.extract()

        # 2. Re-arrange main layout
        new_main = soup.find('main')
        
        video_section = new_main.find('section', class_=lambda c: c and 'border-r' in c)
        video_canvas = video_section.find('div', recursive=False)
        controls_bar = video_section.find('div', class_=lambda c: c and 'h-12' in c)
        
        timeline_section = soup.find(id='timeline-section')
        resizer = soup.find(id='video-resizer')

        # Create bottom panel
        bottom_panel = soup.new_tag('div', id="bottom-panel", **{'class': 'flex flex-col shrink-0 border-t border-white/10 z-30 shadow-2xl', 'style': 'height: 320px;'})
        
        # Move scrubber from ruler to a new wrapper above controls
        scrubber = soup.find(id='video-scrubber')
        if scrubber:
            scrubber.extract()
            # Give it standard styling for a full-width scrubber
            scrubber['class'] = "w-full appearance-none bg-transparent cursor-pointer"
            scrubber['style'] = "height: 6px; outline: none; margin: 0;"
            
            scrubber_wrapper = soup.new_tag('div', **{'class': 'w-full px-4 pt-3 pb-1 bg-surface-container flex items-center justify-center'})
            # We add a custom track style for the scrubber using a wrapper
            track_wrapper = soup.new_tag('div', **{'class': 'w-full relative h-1.5 bg-white/20 rounded-full flex items-center'})
            track_wrapper.append(scrubber)
            # The input range thumb and track will be styled via CSS, but we inject basic Tailwind
            scrubber['class'] += " absolute inset-0 opacity-100 z-10"
            scrubber_wrapper.append(track_wrapper)
            
            bottom_panel.append(scrubber_wrapper)
        
        # Add controls
        if controls_bar:
            controls_bar.extract()
            controls_bar['class'] = ' '.join(controls_bar['class']).replace('border-y', 'border-b').split()
            bottom_panel.append(controls_bar)
            
        # Add timeline section
        if timeline_section:
            timeline_section.extract()
            new_classes = ' '.join(timeline_section['class']).replace('h-64', 'flex-1 min-h-0').replace('border-t', '')
            timeline_section['class'] = new_classes.split()
            bottom_panel.append(timeline_section)

        # Re-assemble main
        new_main.clear()
        
        # Make video canvas standalone
        video_canvas['class'] = ' '.join(video_canvas['class']).replace('flex-1', 'flex-1 min-h-0').split()
        new_main.append(video_canvas)
        
        # Resizer
        if resizer:
            resizer.extract()
            new_main.append(resizer)
            
        new_main.append(bottom_panel)

        # 3. Update JS for Resizer to act on bottom-panel
        # The user wants "subir la linea agranda el timeline, bajar la linea agranda el video"
        # If we drag UP, dy is negative. If we decrease bottom_panel height, timeline shrinks, video grows.
        # Wait, if we drag UP (dy is negative), we want bottom_panel to GROW (increase height), which shrinks the video.
        script_part = script_part.replace("const timelineSection = document.getElementById('timeline-section');", "const timelineSection = document.getElementById('bottom-panel');")
        # In the drag logic, dy is positive when dragging DOWN. 
        # When dragging down (positive dy), newHeight = startHeight - dy => height decreases. This is correct!
        # Because if we drag down, the bottom panel gets shorter, and the video (which is flex-1) gets bigger.
        
        final_html = str(soup) + split_marker + script_part
        
        with open('editor.html', 'w', encoding='utf-8') as f:
            f.write(final_html)
            
        print("UI fixed successfully.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
