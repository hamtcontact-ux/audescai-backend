from bs4 import BeautifulSoup
import re

def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            content = f.read()

        split_marker = '<!-- Rendering Overlay -->'
        html_part, script_part = content.split(split_marker, 1)
        
        soup = BeautifulSoup(html_part, 'html.parser')

        # 1. Remove the "Video Principal" header in the left sidebar
        # It's a div containing a span with text 'Video Principal'
        spans = soup.find_all('span')
        for span in spans:
            if span.string and 'Video Principal' in span.string:
                header_div = span.find_parent('div', class_=lambda c: c and 'border-b' in c)
                if header_div:
                    header_div.decompose()
                    break

        # 2. Remove the timeline-video-block track
        video_block = soup.find(id='timeline-video-block')
        if video_block:
            # We want to remove its parent container which represents the track
            track_container = video_block.find_parent('div', class_=lambda c: c and 'h-16' in c)
            if track_container:
                track_container.decompose()
            else:
                video_block.decompose()

        # Let's also make sure timeline-audio-track is properly inside timeline-canvas
        # Since BeautifulSoup fixes broken HTML, it might have placed the remaining elements correctly or weirdly.
        # Let's check where timeline-audio-track is:
        audio_track = soup.find(id='timeline-audio-track')
        timeline_canvas = soup.find(id='timeline-canvas')
        
        if audio_track and timeline_canvas and audio_track.parent != timeline_canvas:
            # Move it inside timeline_canvas
            timeline_canvas.append(audio_track)

        # 3. Fix the double scrollbar issue. 
        # The user said "elimina la barra espaciadora que hay abajo de la linea de tiempo"
        # The timeline container has:
        # <div class="flex-1 overflow-x-auto overflow-y-hidden relative flex">
        # And timeline_canvas has:
        # <div class="flex-1 overflow-x-auto overflow-y-hidden relative bg-surface-container-low" id="timeline-canvas">
        # Having overflow-x-auto on BOTH the wrapper AND the canvas creates double scrollbars!
        # The wrapper doesn't need overflow-x-auto. It should just be overflow-hidden.
        wrapper = timeline_canvas.find_parent('div', class_=lambda c: c and 'overflow-x-auto' in c)
        if wrapper:
            classes = wrapper.get('class', [])
            if 'overflow-x-auto' in classes:
                classes.remove('overflow-x-auto')
            if 'overflow-hidden' not in classes:
                classes.append('overflow-hidden')
            wrapper['class'] = classes

        final_html = str(soup) + split_marker + script_part
        with open('editor.html', 'w', encoding='utf-8') as f:
            f.write(final_html)
            
        print("Video track removed and scrollbars fixed.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
