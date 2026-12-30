# Welfare Atlas (prototype)

https://welfareatlas.netlify.app

Who works on animal welfare, who funds them, what they tried, and what is missing. Every fact has a source. It began with fish and shrimp and is growing to cover other farmed animals and wild animals.

**This is a draft.** Claude wrote these records from public sources. No person has checked them all, and none of the groups named here have reviewed them. Corrections are welcome.

- `data/`: one small file per organization, person, grant, campaign, gap, and open task. This is the only place facts live.
- `SOURCES.md`: every source the atlas uses, when it was checked, and what it was used for. Written by `tools/build.py`.
- `sources/`: a list of public files that a person downloaded because the site blocks automated visitors. The files belong to other people, so they are not in this repository. Download them there to check the quotes taken from them.
- `CONTRIBUTE.md`: instructions for contributors and their AI assistants.
- `tools/check.py`: checks that every fact has a source and every link leads somewhere. `--quotes` opens the sources and confirms the quotes.
- `tools/build.py`: turns the data into `site/`.  It also writes `contribute.md`, `data.json`, and `llms.txt` for AI agents that read the site directly.

`CONTRIBUTE.md` and `tools/page.html` are edited by hand. Everything in `site/` is generated and not stored here. Netlify runs `tools/build.py` on every change to `main` and puts the result online. If a check fails, the live site stays as it was.

To suggest a change, open an issue or a pull request.
