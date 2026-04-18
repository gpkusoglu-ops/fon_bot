from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api.formatters import TextFormatter

video_id = "XZTc1BX-uyU"
api = YouTubeTranscriptApi()
transcript_list = api.list(video_id)
transcript = transcript_list.find_transcript(['tr', 'en'])
res = transcript.fetch()
formatter = TextFormatter()
text = formatter.format_transcript(res)

with open("/Users/alimacpc/fon/transcript.txt", "w", encoding="utf-8") as f:
    f.write(text)
print("Transcript written to transcript.txt")
