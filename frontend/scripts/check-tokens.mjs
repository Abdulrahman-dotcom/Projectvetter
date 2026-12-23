// Fails if a component hard-codes a colour instead of using a design token.
// Colours may only be defined in src/lib/styles/tokens.css.
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';

const ROOT = 'src';
const ALLOWED = new Set([join('src', 'lib', 'styles', 'tokens.css')]);
const COLOUR = /#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(/;

function walk(dir) {
	return readdirSync(dir).flatMap((name) => {
		const p = join(dir, name);
		return statSync(p).isDirectory() ? walk(p) : [p];
	});
}

const offenders = [];
for (const file of walk(ROOT)) {
	if (!/\.(svelte|css)$/.test(file) || ALLOWED.has(file)) continue;
	readFileSync(file, 'utf8')
		.split('\n')
		.forEach((line, i) => {
			// Ignore attribute values like href="#main" and SVG fill="currentColor".
			if (COLOUR.test(line.replace(/href="#[^"]*"/g, ''))) {
				offenders.push(`${relative('.', file)}:${i + 1}: ${line.trim()}`);
			}
		});
}

if (offenders.length) {
	console.error('Hard-coded colours found (use var(--color-*) tokens instead):');
	offenders.forEach((o) => console.error('  ' + o));
	process.exit(1);
}
console.log('check-tokens: no hard-coded colours.');
