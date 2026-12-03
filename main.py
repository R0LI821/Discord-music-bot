import discord
import yt_dlp
import edge_tts
import asyncio
import imageio_ffmpeg
import os
from discord.ext import commands
from discord import app_commands
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("TOKEN")

if TOKEN is None:
    print("No TOKEN in .env file!")

class BOT:

    def __init__(self, player):
        intents = discord.Intents.default()

        self.bot = commands.Bot(
            command_prefix="!",
            intents=intents
        )

        self.activity = discord.Activity(
            type=discord.ActivityType.watching,
            name="Ezt nézi: Trash City"
        )

        self.slash_commands = {
        "play": self.bot.tree.command(name="play", description="Play music from a YouTube link")(player.play),
        "pause": self.bot.tree.command(name="pause", description="Pauses the currently played music")(player.pause),
        "resume": self.bot.tree.command(name="resume", description="Resumes playing the currently paused music")(player.resume),
        "tts": self.bot.tree.command(name="tts", description="Plays a TTS message in your voice channel")(player.tts),
        "join": self.bot.tree.command(name="join", description="The bot joins in your voice channel")(player.join)
        }

        self.bot.event(self.on_ready)

    async def on_ready(self):
        await self.bot.tree.sync()
        print(f"Synced {len(self.slash_commands)} commands!")
        print(f"Online: {self.bot.user}")
        await self.bot.change_presence(activity=self.activity)

class MusicPlayer:

    def __init__(self):
        self.voice_client = None
        self.user_channel = None
        self.queue = asyncio.Queue()

    async def join(self, interaction: discord.Interaction):

        user_channel = interaction.user.voice.channel

        if user_channel is None:
            await interaction.response.send_message("Not in a voice channel!", ephemeral=True)

            return False

        if self.voice_client and self.voice_client.is_connected():

            if self.voice_client.channel is user_channel:
                await interaction.response.send_message("Already in your channel!", ephemeral=True)

                return False

            await self.voice_client.move_to(user_channel)
            await interaction.response.send_message("Moved to your channel!", ephemeral=True)

        else: 

            self.voice_client = await user_channel.connect()
            await interaction.response.send_message("Joined your channel!", ephemeral=True)

            return True

    @app_commands.describe(text="The message you want to play")
    async def tts(self, interaction: discord.Interaction, text: str):

        await interaction.response.defer(ephemeral=True)

        voice = edge_tts.Communicate(text=f"{interaction.user.display_name}mondja{text}",
                voice="hu-HU-TamasNeural",
                rate="-5%",
        )
        await voice.save("tts.mp3")

        source = discord.FFmpegPCMAudio("tts.mp3")

        await interaction.followup.send("Playing...", ephemeral=True)

        self.voice_client.play(source)

    async def resume(self, interaction: discord.Interaction):
        if self.voice_client.is_paused():
            self.voice_client.resume()

            await interaction.response.send_message("Resumed playing!", ephemeral=True)

            return

        if self.voice_client.is_playing():
            await interaction.response.send_message("Music is already playing!", ephemeral=True)

            return

        if self.voice_client is None:
            await interaction.response.send_message("Not in a voice channel!", ephemeral=True)

    async def pause(self, interaction: discord.Interaction):

        if self.voice_client.is_playing():
            self.voice_client.pause()

            await interaction.response.send_message("Music paused!", ephemeral=True)

            return

        if self.voice_client.is_paused():
            await interaction.response.send_message("Music is already paused!", ephemeral=True)

            return

        if self.voice_client is None:
            await interaction.response.send_message("Not in a voice channel!", ephemeral=True)

    def validate_url(self, link):
        options = {
            "quiet": False,
            "no_warnings": True,
            "noplaylist": True,
            "format": "bestaudio/best"
        }
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(link, download=False)

            print(info["url"])

            return info

    def after_playback(self, error):
        if error:
            print(error)

        asyncio.run_coroutine_threadsafe(self.play_next(), self.loop)

    async def play_next(self):

        if self.queue.empty():

            return

        song = await self.queue.get()

        ffmpeg_options = {
                "options": "-vn"
                            }

        source = discord.FFmpegPCMAudio(song["url"], executable=imageio_ffmpeg.get_ffmpeg_exe(), **ffmpeg_options)

        self.voice_client.play(source, after=self.after_playback)

    @app_commands.describe(
                link = "The Youtube link of the music"
        )
    async def play(self, interaction: discord.Interaction, link: str):
            self.link = link

            await interaction.response.defer(ephemeral=False)

            if interaction.user.voice is None:

                await interaction.followup.send("Join a voice channel first!")

                return False

            self.loop = asyncio.get_running_loop()

            self.user_channel = interaction.user.voice.channel

            if self.voice_client is None or not self.voice_client.is_connected():

                self.voice_client = await self.user_channel.connect()

            elif self.voice_client.channel != self.user_channel:

                await self.voice_client.move_to(self.user_channel)

            self.song = await asyncio.to_thread(self.validate_url, link)

            self.song = {"url": self.song["url"],
                         "title": self.song["title"],
                         "link": link}

            await self.queue.put(self.song)

            if not self.voice_client.is_playing() and not self.voice_client.is_paused():
                await self.play_next()

            await interaction.followup.send(f"""Added to queue: **{self.song["title"]}**
{self.link}"""
)

player = MusicPlayer()
dc_bot = BOT(player)

if __name__ == "__main__":
    dc_bot.bot.run(TOKEN)