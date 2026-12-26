// path_figure.html + late_figure.html -> page.html (one page, two figures)
const fs = require('fs'), a = fs.readFileSync('path_figure.html', 'utf8'), b = fs.readFileSync('late_figure.html', 'utf8');
const fig = b.match(/<figure[\s\S]*<\/figure>/)[0], extra = '.tk{font-size:15px}.b{font-weight:700}.pc{fill:var(--text-secondary);font-size:11.5px}figure+figure{margin-top:40px}';
if (a.split('</figure></main>').length !== 2 || a.split('</style>').length !== 2) throw new Error('layout');
fs.writeFileSync('page.html', a.replace('</style>', () => extra + '</style>').replace('</figure></main>', () => '</figure>' + fig + '</main>'));
