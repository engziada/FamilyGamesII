import json
from jinja2 import Environment, FileSystemLoader
import os

# Game catalog
GAME_CATALOG = {
    'charades':          {'title': 'بدون كلام',        'icon': 'fa-mask',            'mouthBased': False, 'disabled': False},
    'pictionary':        {'title': 'ارسم وخمن',        'icon': 'fa-paint-brush',     'mouthBased': False, 'disabled': True},
    'trivia':            {'title': 'بنك المعلومات',     'icon': 'fa-lightbulb',       'mouthBased': False, 'disabled': False},
    'rapid_fire':        {'title': 'الأسئلة السريعة',   'icon': 'fa-bolt',            'mouthBased': False, 'disabled': False},
    'math_speed':        {'title': 'حساب سريع',        'icon': 'fa-calculator',      'mouthBased': False, 'disabled': False},
    'twenty_questions':  {'title': 'عشرين سؤال',       'icon': 'fa-question-circle', 'mouthBased': True, 'disabled': False},
    'riddles':           {'title': 'الألغاز',           'icon': 'fa-brain',           'mouthBased': False, 'disabled': False},
    'bus_complete':      {'title': 'أتوبيس كومبليت',    'icon': 'fa-bus',             'mouthBased': False, 'disabled': False},
    'who_am_i':          {'title': 'من أنا؟',           'icon': 'fa-user-secret',     'mouthBased': True, 'disabled': False},
    'meen_yazood':       {'title': 'مين يزوّد؟',        'icon': 'fa-gavel',           'mouthBased': True, 'disabled': False},
}

# Convex backend URL: override with the CONVEX_URL env var (e.g. preview
# deployments); falls back to the production deployment.
CONVEX_URL = os.environ.get(
    'CONVEX_URL', 'https://ardent-axolotl-586.eu-west-1.convex.cloud')

def url_for(endpoint, filename=None):
    if endpoint == 'static':
        return f'/static/{filename}'
    return '/'

# Set up Jinja environment
env = Environment(loader=FileSystemLoader('templates'))
env.globals['url_for'] = url_for
env.globals['convex_url'] = CONVEX_URL

# Render index.html
template = env.get_template('index.html')
index_html = template.render(game_catalog=GAME_CATALOG, convex_url=CONVEX_URL)

with open('index.html', 'w', encoding='utf-8') as f:
    f.write(index_html)

# Save catalog.json for client-side use
with open('static/data/catalog.json', 'w', encoding='utf-8') as f:
    json.dump(GAME_CATALOG, f, ensure_ascii=False, indent=2)

print('Built index.html and static/data/catalog.json')
