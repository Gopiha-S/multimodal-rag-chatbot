from gtts import gTTS

text = "Hello, my name is Gopiha. This is a test recording for speech transcription."

tts = gTTS(text=text, lang="en")
tts.save("test.mp3")

print("Created:", "C:\\Users\\HP\\Desktop\\test.mp3")