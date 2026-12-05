import { readFileSync } from 'node:fs';
import katex from 'katex';

// Keep this regex in sync with web/src/app/shared/math-text.component.ts (an escaped \$ is money, not math).
const MATH = /(?<!\\)\$\$([\s\S]+?)(?<!\\)\$\$|(?<!\\)\$((?:\\\$|[^$\n])+?)(?<!\\)\$/g;

function render(tex, displayMode) {
  // KaTeX warnings and logging macros can expose formula text.
  const { log, warn, error } = console;
  console.log = console.warn = console.error = () => {};
  try {
    katex.renderToString(tex, { displayMode, throwOnError: true });
  } finally {
    Object.assign(console, { log, warn, error });
  }
}

function main(path) {
  if (!path) {
    console.error('Usage: npm run check-latex -- <bank.json>');
    return 2;
  }

  let source;
  try {
    source = readFileSync(path, 'utf8');
  } catch {
    console.error('Cannot read bank file. Check that the path exists and is readable.');
    return 2;
  }

  let bank;
  try {
    bank = JSON.parse(source);
  } catch {
    console.error('Invalid JSON in bank file.');
    return 2;
  }

  if (bank?.version !== 1 || !Array.isArray(bank.questions)) {
    console.error('Invalid bank format. Expected version 1 and a questions array.');
    return 2;
  }

  let checked = 0;
  let failures = 0;
  for (const question of bank.questions) {
    const fields = [
      ['stem', question?.stem],
      ['options.A', question?.options?.A],
      ['options.B', question?.options?.B],
      ['options.C', question?.options?.C],
      ['options.D', question?.options?.D],
    ];
    if (question?.solution !== undefined) fields.push(['solution', question.solution]);
    if (typeof question?.id !== 'string' || fields.some(([, value]) => typeof value !== 'string')) {
      console.error('Invalid question format. Expected a string ID and text fields.');
      return 2;
    }

    for (const [field, value] of fields) {
      for (const [, display, inline] of value.matchAll(MATH)) {
        checked++;
        try {
          render(display ?? inline, display !== undefined);
        } catch (err) {
          failures++;
          let diagnostic = 'KaTeX rendering error';
          if (err instanceof katex.ParseError) {
            diagnostic = err.name;
            if (Number.isInteger(err.position)) diagnostic += ` at position ${err.position + 1}`;
          }
          const id = JSON.stringify(question.id).slice(1, -1);
          console.error(`${id} ${field}: ${diagnostic}`);
        }
      }
    }
  }

  console.log(`${checked} formulas checked, ${failures} failures`);
  return failures > 0 ? 1 : 0;
}

process.exitCode = main(process.argv[2]);
