import re
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api.formatters import TextFormatter

url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ" # Never gonna give you up
pattern = r'(?:https?:\/\/)?(?:www\.)?(?:youtube\.com\/(?:[^\/\n\s]+\/\S+\/|(?:v|e(?:mbed)?)\/|\S*?[?&]v=)|youtu\.be\/)([a-zA-Z0-9_-]{11})'
match = re.search(pattern, url)
video_id = match.group(1) if match else None
print(f"Extracted ID: {video_id}")

try:
    transcript_list = YouTubeTranscriptApi.get_transcript(video_id, languages=['en', 'tr'])
    formatter = TextFormatter()
    text = formatter.format_transcript(transcript_list)
    print("Transcript characters: ", len(text))
    print("Sample:", text[:100])
except Exception as e:
    print(f"Error: {e}")
