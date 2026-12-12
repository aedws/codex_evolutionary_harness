"""Build an experimental resource-bound wiki validator without editing the source seed."""
from pathlib import Path

INSERT = '''
class _RolePage(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []

    def handle_starttag(self, tag, attrs):
        require(tag not in ('base', 'script', 'iframe', 'object', 'embed', 'form', 'svg'), 'Active content in static role page')
        require(len([key for key, value in attrs if key=='href']) <= 1, 'Ambiguous link')
        for key, value in attrs:
            require(not key.startswith('on') and key not in ('srcdoc', 'action', 'formaction'), 'Active attribute')
            if key == 'href':
                require(tag in ('a', 'area') and value is not None, 'Unexpected reference')
                self.links.append(value.strip())

def role_links(raw):
    parser = _RolePage()
    parser.feed(raw)
    parser.close()
    return parser.links

def policy_digest(contract):
    resources = sorted((n['id'], n['parent'], n['page'], sorted(n['grants']['read'])) for n in contract['nodes'])
    return hashlib.sha256(canonical({'schema':'bound-pages-1','roles':contract['roles'],
        'access':contract['access'],'root':contract['root'],'resources':resources,
        'adapter':contract['adapter']})).hexdigest()

'''

def apply(directory: Path):
    path=directory/"wiki_core.py"
    source=path.read_text(encoding="utf8")
    start=source.index("    policy = {'roles': roles")
    end=source.index("def allowed(",start)
    text=source[:start]+"""    require(interview['policy_digest'] == policy_digest(contract), 'Page or policy changed; new owner decision required')
    return by_id

from html.parser import HTMLParser
"""+INSERT+source[end:]
    old=next(s for s in text.splitlines() if "for href in re.findall" in s)
    text=text.replace(old,"                for href in role_links(raw):")
    path.write_bytes(text.encode('utf8'))
