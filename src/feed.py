"""Talks -> audio for Spotify, Apple Podcasts and the rest. They read feed.xml (made by build.py) and pick up new episodes themselves.

  python3 src/feed.py          every talk without audio: download from YouTube, mp3, upload to the GitHub release "audio"
  python3 src/feed.py --test   self-check
The feed links to digitalnomadpodcast.com/audio/<id>.mp3, which vercel.json forwards to GitHub: free, and we can move later
without losing a listener. shortcut: GitHub has no listener statistics, Spotify and Apple show those in their own dashboards."""
import glob, html, json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__)); DATA = HERE + "/episodes.json"
REPO, TAG = "jobbaltes/digitalnomadpodcast", "audio"
os.environ["PATH"] = f"{os.path.expanduser('~')}/.local/bin:/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")
swears = lambda captions: "[ __ ]" in html.unescape(captions).replace("\u00a0", " ")  # how YouTube writes a swear word; Apple wants those episodes marked


def run(*a, t=3600): return subprocess.run(a, check=True, capture_output=True, text=True, timeout=t).stdout


def one(vid):
    try:
        with tempfile.TemporaryDirectory() as tmp:
            run("yt-dlp", "-q", "--no-warnings", "-f", "bestaudio", "--write-auto-subs", "--sub-langs", "en-orig,en", "--sub-format", "vtt", "-o", tmp + "/a.%(ext)s", "--", vid)
            src = next(p for p in glob.glob(tmp + "/a.*") if not p.endswith(".vtt")); mp3 = f"{tmp}/{vid}.mp3"
            run("ffmpeg", "-v", "error", "-i", src, "-vn", "-ac", "1", "-ar", "44100", "-b:a", "96k", "-map_metadata", "-1", mp3)
            sec = round(float(run("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp3)))
            run("gh", "release", "upload", TAG, mp3, "-R", REPO, "--clobber")
            return vid, {"bytes": os.path.getsize(mp3), "seconds": sec, "explicit": any(swears(open(p).read()) for p in glob.glob(tmp + "/*.vtt"))}
    except (subprocess.SubprocessError, OSError, StopIteration, ValueError) as x:
        print(vid, "no audio, tried again next time:", repr(x)[:120], (getattr(x, "stderr", "") or "")[-200:], flush=True); return vid, None


def main():
    todo = [e["id"] for e in json.load(open(DATA)) if e["kind"] == "talk" and "audio" not in e]
    if not todo: return 0
    if subprocess.run(["gh", "release", "view", TAG, "-R", REPO], capture_output=True).returncode:
        run("gh", "release", "create", TAG, "-R", REPO, "-t", "Podcast audio", "-n", "The audio files behind feed.xml.")
    with ThreadPoolExecutor(4) as p:
        for vid, a in p.map(one, todo):
            if not a: continue
            eps = json.load(open(DATA)); next(e for e in eps if e["id"] == vid)["audio"] = a
            json.dump(eps, open(DATA, "w"), indent=1, ensure_ascii=False); print(vid, a, flush=True)
    return sum("audio" not in e for e in json.load(open(DATA)) if e["kind"] == "talk")


if __name__ == "__main__":
    if "--test" in sys.argv: assert swears("what the [&nbsp;__&nbsp;] is") and not swears("a [music] b"); print("test ok")
    else: sys.exit(1 if main() else 0)
