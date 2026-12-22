"""Upload generated HTML, then invalidate the configured Bunny pull zone."""

import os
from pathlib import Path
import re
import sys
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirects(HTTPRedirectHandler):
	def redirect_request(self, req, fp, code, msg, headers, newurl):
		return None


def deploy(root):
	names = (
		'BUNNY_STORAGE_HOST', 'BUNNY_STORAGE_ZONE', 'BUNNY_PULL_ZONE_ID',
		'BUNNY_STORAGE_ACCESS_KEY', 'BUNNY_API_KEY',
	)
	config = {name: os.environ.get(name, '').strip() for name in names}
	for name, value in config.items():
		if not value:
			raise ValueError(f'Missing {name}')
	host = config['BUNNY_STORAGE_HOST']
	zone = config['BUNNY_STORAGE_ZONE']
	pull_zone = config['BUNNY_PULL_ZONE_ID']
	if not re.fullmatch(r'(?:[a-z0-9-]+\.)?storage\.bunnycdn\.com', host):
		raise ValueError('Use the Bunny Storage primary-region hostname, without https://')
	if not re.fullmatch(r'[A-Za-z0-9_-]+', zone):
		raise ValueError('Invalid storage zone name')
	if not re.fullmatch(r'[1-9][0-9]*', pull_zone):
		raise ValueError('Pull zone ID must be a positive integer')
	root = Path(root)
	if not (root / 'index.html').is_file() or not (root / 'index.html').stat().st_size:
		raise ValueError('Build output must contain a nonempty index.html')
	paths = sorted(root.rglob('*'))
	if any(path.is_symlink() for path in paths):
		raise ValueError('Build output must not contain symlinks')
	files = [path for path in paths if path.is_file()]
	opener = build_opener(NoRedirects())
	for path in files:
		relative = path.relative_to(root).as_posix()
		url = f'https://{host}/{zone}/{quote(relative, safe="/")}'
		request = Request(url, data=path.read_bytes(), method='PUT', headers={
			'AccessKey': config['BUNNY_STORAGE_ACCESS_KEY'],
			'Content-Type': 'application/octet-stream',
		})
		with opener.open(request, timeout=120) as response:
			response.read()
		print(f'Uploaded {relative}', flush=True)
	request = Request(
		f'https://api.bunny.net/pullzone/{pull_zone}/purgeCache',
		data=b'', method='POST', headers={'AccessKey': config['BUNNY_API_KEY']},
	)
	with opener.open(request, timeout=120) as response:
		response.read()
	print(f'Uploaded {len(files)} files; pull-zone cache purge requested.', flush=True)


if __name__ == '__main__':
	deploy(sys.argv[1])
