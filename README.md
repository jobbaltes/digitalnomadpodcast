# digitalnomadpodcast.com

Static site of the Digital Nomad Podcast: every episode with its lessons and the moment they are said. Hosted on Vercel (no build step).

- `src/episodes.json`: all content. Change a lesson, title or intro here. Remove an episode = remove its block (its id stays in `src/seen.json`, so it does not come back) and delete `episodes/<slug>.html`.
- `python3 src/build.py --check`: writes every page, the sitemap and `llms.txt`, then checks links, titles and data.
- `python3 src/update.py`: new long video on the channel -> transcript -> lessons -> page -> push (live). Runs daily on Job's Mac (launchd `com.jobbaltes.dnp-site`, 12:40). Every lesson must quote a sentence that is really in the transcript. It stops when there are uncommitted changes in this folder.
- Never edit the HTML files by hand: `build.py` overwrites them.
- Visits: `site.js` sends to the same counter as jobbaltes.com, without cookies. Numbers: jobbaltes.com/content-dashboard, Website, digitalnomadpodcast.com. Open the site once with `?internal=1` to leave your own device out.
- Spotify is left out on purpose for now.
