import { readFileSync, writeFileSync } from 'node:fs';

let code = readFileSync('main.tsx', 'utf8');

if (code.includes("from './Ambient'")) {
  console.log('main.tsx is already updated.');
} else {
  const css = "import './index.css';";
  const header = '<header ';
  if (!code.includes(css) || !code.includes(header)) {
    throw new Error('Could not find the insert points. main.tsx was not changed.');
  }

  writeFileSync('main.backup.tsx', code);
  code = code
    .replace(css, `${css}\nimport Ambient from './Ambient';`)
    .replace(header, `<Ambient calm={Boolean(plan)} party={approved} />\n      ${header}`);

  writeFileSync('main.tsx', code);
  console.log('Done. Your original is saved as main.backup.tsx.');
}