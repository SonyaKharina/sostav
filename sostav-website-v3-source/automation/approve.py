#!/usr/bin/env python3
"""Explicit human approval of a reviewed article version."""
import argparse, datetime as dt, json
from build import ROOT, digest, editorial_errors, read_articles
p=argparse.ArgumentParser();p.add_argument('slug');p.add_argument('--editor',required=True);p.add_argument('--confirm-reviewed',action='store_true',required=True);a=p.parse_args()
article=next((x for x in read_articles() if x['slug']==a.slug),None)
if not article: p.error('Unknown article slug')
if not a.editor.strip():p.error('Editor name required')
errors=editorial_errors(article)
if errors: p.error('; '.join(errors))
article['status']='approved';article['approval']={'editor':a.editor,'at':dt.datetime.now(dt.timezone.utc).isoformat(),'hash':digest(article)}
f=ROOT/'content/articles'/f'{a.slug}.json';f.write_text(json.dumps(article,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print('Approved:',article['id'])
