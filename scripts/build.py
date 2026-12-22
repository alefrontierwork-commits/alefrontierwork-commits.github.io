from pathlib import Path
import argparse,shutil
from feed import read,validate

root=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser()
p.add_argument('--out',default=root/'_site',type=Path)
p.add_argument('--feeds',default=root/'data/feeds.json',type=Path)
args=p.parse_args()
validate(read(root/'data/channels.json',[]),read(args.feeds,{}))
out=args.out.resolve()
out.mkdir(parents=True,exist_ok=True)
if any(out.iterdir()): raise SystemExit('Output directory must be empty')
for item in ['index.html','assets/style.css','assets/app.js','assets/guardians.png','assets/guardians-448.png','assets/guardians-896.png','assets/favicon.png','assets/logo-mark.png','assets/og-cover.png']:
 target=out/item
 target.parent.mkdir(parents=True,exist_ok=True)
 shutil.copyfile(root/item,target)
(out/'data').mkdir()
shutil.copyfile(args.feeds,out/'data/feeds.json')
(out/'.nojekyll').touch()
print('Assembled static site:',out)
