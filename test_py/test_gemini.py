import google.genai as genai

# Configure the client (use environment variable in production)
client = genai.Client(api_key="AIzaSyB5PizbavKkpBiIc-mpczvmKkKV2PgbFcg")


dream = """
I fell in love… but in a dream.

Last night, I had a very strange and emotionally intense dream. I met a girl for the first time. She was beautiful, with long brown hair. It wasn’t a sexual dream at all — it was something soft, calm, and deeply emotional.

We didn’t do anything special. We mostly talked. But from the very beginning, I felt an immediate connection. I don’t even know if the feeling was mutual in the dream, but I could feel my heart beating, like everything was real. The emotions felt incredibly strong.

Honestly, I would give all the gold in the world just to have the same dream again.

When I woke up, I felt an immense emptiness. A sadness I couldn’t really explain. I felt a bit depressed for the entire day. Even small things affected me more than usual. At one point, a teacher yelled at me, and I almost cried — something that normally wouldn’t affect me at all.

I know it was “just a dream,” but the emotions were very real. And that’s what disturbs me the most.

Has this ever happened to you? Feeling like you lost someone who never really existed?
"""

# Generate text
response = client.models.generate_content(
    model="gemini-2.0-flash",
    contents="Psychoanalyse t dream: {}".format(dream)
)

print(response.text)
