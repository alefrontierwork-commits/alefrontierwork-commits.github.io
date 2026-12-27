# AleFrontier Field Logs

A single English-language page with Raphael’s forest artwork in a compact hero, six visible channel cards and dated recent post links. It does not collect visitor data and does not sell anything.

## Preview without publishing

From this folder, run `python -B scripts/build.py`, then `python -m http.server 8080 --bind 127.0.0.1 --directory _site`. Open `http://127.0.0.1:8080/`. The source includes a verified initial snapshot from the six official feeds, plus permanent blog links.

## Feed behavior

The GitHub Actions build reads the six official feeds over HTTPS, validates the manifests and builds the Pages artifact. Recent post links remain on their original domains. Post links display their original RSS titles, including Korean; the site interface is English. If a feed is down, the build keeps its last validated posts when available. The displayed data-update timestamp changes only when the post content changes. A separate "Last checked" time shows the last run that read at least one feed successfully, so a quiet week no longer looks like a stopped workflow. Feed cache goes to Actions cache, not into Git commits.

## Deployment after owner approval

Target: `alefrontierwork-commits/alefrontierwork-commits.github.io`, branch `main`, Pages source **GitHub Actions**. Use the [GitHub custom Pages workflow instructions](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages). Run manually first with **publish** cleared to inspect the build. Then run with **publish** checked to deploy. Once installed on the default branch and enabled, the two-hour schedule also deploys automatically. Do not upload this package into an existing site without checking whether it would replace that site. The existing WordPress site and DNS are out of scope.

## Verification

`python -B -m unittest discover -s tests -v` · `node --check assets/app.js` · `python -B scripts/feed.py validate`
