#!/usr/bin/env node

/**
 * mermaid-export.mjs — Convert Mermaid diagrams to images.
 *
 * Wraps @mermaid-js/mermaid-cli (mmdc) with automatic dependency
 * management and a simplified interface for common export tasks.
 *
 * Usage:
 *   node mermaid-export.mjs <input> <output> [options]
 *
 * Input:
 *   .mmd file     — A standalone Mermaid diagram file.
 *   .md file      — A Markdown file; all ```mermaid blocks are extracted
 *                   and exported individually.
 *
 * Output:
 *   file path     — Output file (format inferred from extension: .png, .svg, .pdf).
 *   directory     — When input is .md, each diagram is exported to this
 *                   directory as diagram-1.<format>, diagram-2.<format>, etc.
 *
 * Options:
 *   --format <fmt>       Output format: png, svg, pdf (default: inferred from output extension, or png)
 *   --theme <name>       Mermaid theme: default, dark, forest, neutral (default: default)
 *   --background <color> Background color, e.g. "white", "transparent", "#f0f0f0" (default: white)
 *   --scale <number>     Pixel scale factor for PNG output (default: 2)
 *   --config <path>      Path to a Mermaid JSON config file
 *   --puppeteer <path>   Path to a Puppeteer config JSON file
 *   --quiet              Suppress informational output
 *   --help               Show this help message
 *
 * Examples:
 *   node mermaid-export.mjs diagram.mmd diagram.png
 *   node mermaid-export.mjs diagram.mmd diagram.svg --theme dark
 *   node mermaid-export.mjs README.md ./images/ --format png --scale 3
 *   node mermaid-export.mjs flow.mmd flow.pdf --background transparent
 *
 * Dependencies:
 *   - Node.js >= 18.19
 *   - @mermaid-js/mermaid-cli: a global mmdc, or fetched by npx on first use (version 12 on
 *     Node.js 22.13 or later, version 11 on older ones)
 */

import { execFileSync } from "node:child_process";
import { readFileSync, writeFileSync, mkdirSync, mkdtempSync, existsSync, rmSync } from "node:fs";
import { resolve, extname, basename, delimiter, join, dirname } from "node:path";
import { tmpdir } from "node:os";

// ---------------------------------------------------------------------------
// Argument parsing
// ---------------------------------------------------------------------------

function printHelp() {
  const lines = readFileSync(new URL(import.meta.url), "utf8")
    .split("\n")
    .slice(3); // skip shebang, blank line, and "/**"
  const helpLines = [];
  for (const line of lines) {
    if (line.startsWith(" */")) break;
    helpLines.push(line.replace(/^ \* ?/, ""));
  }
  console.log(helpLines.join("\n"));
}

function parseArgs(argv) {
  const positional = [];
  const opts = {
    format: null,
    theme: "default",
    background: "white",
    scale: 2,
    config: null,
    puppeteer: null,
    quiet: false,
  };

  let i = 0;
  while (i < argv.length) {
    const arg = argv[i];
    if (arg === "--help" || arg === "-h") {
      printHelp();
      process.exit(0);
    } else if (arg === "--quiet") {
      opts.quiet = true;
    } else if (arg === "--format" && i + 1 < argv.length) {
      opts.format = argv[++i];
    } else if (arg === "--theme" && i + 1 < argv.length) {
      opts.theme = argv[++i];
    } else if (arg === "--background" && i + 1 < argv.length) {
      opts.background = argv[++i];
    } else if (arg === "--scale" && i + 1 < argv.length) {
      opts.scale = Number(argv[++i]);
    } else if (arg === "--config" && i + 1 < argv.length) {
      opts.config = resolve(argv[++i]);
    } else if (arg === "--puppeteer" && i + 1 < argv.length) {
      opts.puppeteer = resolve(argv[++i]);
    } else if (!arg.startsWith("-")) {
      positional.push(arg);
    } else {
      console.error(`Unknown option: ${arg}`);
      process.exit(1);
    }
    i++;
  }

  if (positional.length < 2) {
    console.error("Error: Both <input> and <output> are required.\n");
    printHelp();
    process.exit(1);
  }

  return { input: resolve(positional[0]), output: resolve(positional[1]), ...opts };
}

// ---------------------------------------------------------------------------
// Mermaid block extraction from Markdown
// ---------------------------------------------------------------------------

/**
 * Return the source of every mermaid fence. Follows the CommonMark rules that matter here: a
 * fence is three or more backticks or tildes, and it closes on a fence of the same character, at
 * least as long, in the same block quote and list item, or where that container ends. Anything else inside it is only text, so a documentation
 * example that shows a fence is not exported.
 */
function extractMermaidBlocks(markdownContent) {
  const blocks = [];
  let open = null;
  const lists = []; // the column where the content of each enclosing list item starts
  const close = () => {
    if (open.mermaid) blocks.push(open.lines.join("\n"));
    open = null;
  };
  for (const line of markdownContent.split(/\r?\n/)) {
    if (open) {
      // Remove the opening fence's own quote markers. Fewer of them means that the quote ended.
      const quote = new RegExp(open.quotes ? `^(?:\\s*>){${open.quotes}} ?` : "^").exec(line);
      const text = quote ? line.slice(quote[0].length) : "";
      const indent = /^\s*/.exec(text)[0].length;
      if (!quote || (text.trim() !== "" && indent < open.container)) {
        close();
      } else {
        const fence = /^\s*(`{3,}|~{3,})\s*$/.exec(text);
        if (fence && fence[1][0] === open.char && fence[1].length >= open.length && indent <= open.container + 3) {
          close();
        } else {
          // Drop the fence's own indentation, keeping any deeper indentation (mindmaps need it).
          open.lines.push(text.slice(Math.min(indent, open.indent)));
        }
        continue;
      }
    }
    // A fence can follow quote markers and list markers on its own line.
    const [, quotePart = "", listPart] = /^((?:\s*>)+ ?)?((?:\s|(?:[-*+]|\d{1,9}[.)])\s)*)/.exec(line);
    const rest = line.slice(quotePart.length + listPart.length);
    if (rest !== "" || /\S/.test(listPart)) {
      // Less indentation than an item's content means that the item ended.
      const indent = /^\s*/.exec(listPart)[0].length;
      while (lists.length && lists.at(-1) > indent) lists.pop();
      if (/\S/.test(listPart)) lists.push(listPart.length);
    }
    const container = lists.at(-1) ?? 0;
    // Four spaces make an indented code block, unless they indent a list item's content.
    if (!container && listPart.replace(/\t/g, "    ").length > 3) continue;
    const fence = /^(`{3,}|~{3,})\s*(.*?)\s*$/.exec(rest);
    if (!fence || (fence[1][0] === "`" && fence[2].includes("`"))) continue;
    open = {
      char: fence[1][0],
      length: fence[1].length,
      quotes: quotePart.split(">").length - 1,
      indent: listPart.length,
      container,
      mermaid: /^mermaid(\s|$)/i.test(fence[2]),
      lines: [],
    };
  }
  if (open) close(); // an unclosed fence runs to the end
  return blocks;
}

// ---------------------------------------------------------------------------
// mmdc invocation
// ---------------------------------------------------------------------------

// Pinned to a major version, since a new one can drop options (12 removed -w) or raise the Node.js floor.
const [nodeMajor, nodeMinor] = process.versions.node.split(".").map(Number);
const MERMAID_CLI = `@mermaid-js/mermaid-cli@${nodeMajor > 22 || (nodeMajor === 22 && nodeMinor >= 13) ? 12 : 11}`;

/**
 * Find how to start mermaid-cli, as [command, ...leading arguments].
 *
 * On Windows, npm installs `mmdc` and `npx` as .cmd files, which Node refuses to start without a
 * shell (CVE-2024-27980), and a shell would reinterpret paths and colors in the arguments. So
 * Windows runs the JavaScript entry points behind them with this Node instead.
 */
function resolveMmdc() {
  if (process.platform !== "win32") {
    try {
      execFileSync("mmdc", ["--version"], { stdio: "pipe" });
      return ["mmdc"];
    } catch {
      return ["npx", "--yes", MERMAID_CLI];
    }
  }
  const pathDirs = (process.env.Path ?? process.env.PATH ?? "").split(delimiter).filter(Boolean);
  for (const dir of pathDirs) {
    const cli = join(dir, "node_modules", "@mermaid-js", "mermaid-cli", "src", "cli.js");
    if (existsSync(join(dir, "mmdc.cmd")) && existsSync(cli)) return [process.execPath, cli];
  }
  for (const dir of [dirname(process.execPath), ...pathDirs]) {
    const npx = join(dir, "node_modules", "npm", "bin", "npx-cli.js");
    if (existsSync(npx)) return [process.execPath, npx, "--yes", MERMAID_CLI];
  }
  console.error("Error: mermaid-cli and npx were not found. Install Node.js with npm, or run: npm install -g @mermaid-js/mermaid-cli");
  process.exit(1);
}

function runMmdc(inputPath, outputPath, opts) {
  const args = [
    "-i", inputPath,
    "-o", outputPath,
    "-t", opts.theme,
    "-b", opts.background,
    "--scale", String(opts.scale),
  ];

  if (opts.config) {
    args.push("-c", opts.config);
  }
  if (opts.puppeteer) {
    args.push("-p", opts.puppeteer);
  }

  const [command, ...leading] = opts.mmdc;
  execFileSync(command, [...leading, ...args], { stdio: opts.quiet ? "pipe" : "inherit" });
}

// ---------------------------------------------------------------------------
// Main
// ---------------------------------------------------------------------------

function reportFailure(what, error) {
  // Without stderr (not captured, or the CLI never started), the message says what failed.
  const details = error.stderr?.toString().trim() || error.message;
  console.error(`Error: could not export ${what}.\n${details}`);
}

function main() {
  const opts = parseArgs(process.argv.slice(2));
  const inputExt = extname(opts.input).toLowerCase();

  if (!existsSync(opts.input)) {
    console.error(`Error: Input file not found: ${opts.input}`);
    process.exit(1);
  }

  const content = readFileSync(opts.input, "utf8");

  // Determine export format
  const outputExt = extname(opts.output).toLowerCase();
  const isMarkdown = inputExt === ".md" || inputExt === ".markdown";
  const format = opts.format || (outputExt && !isMarkdown ? outputExt.slice(1) : "png");
  const validFormats = ["png", "svg", "pdf"];
  if (!validFormats.includes(format)) {
    console.error(`Error: Unsupported format "${format}". Use: ${validFormats.join(", ")}`);
    process.exit(1);
  }

  if (!isMarkdown && outputExt && outputExt.slice(1) !== format) {
    console.error(`Error: --format ${format} does not match the output file ${basename(opts.output)}`);
    process.exit(1);
  }

  if (isMarkdown) {
    // Markdown mode: extract all mermaid blocks
    const blocks = extractMermaidBlocks(content);
    if (blocks.length === 0) {
      console.error("Error: No ```mermaid blocks found in the Markdown file.");
      process.exit(1);
    }

    // Output must be a directory
    const outDir = opts.output;
    mkdirSync(outDir, { recursive: true });

    opts.mmdc = resolveMmdc();
    if (!opts.quiet) {
      console.log(`Found ${blocks.length} diagram(s) in ${basename(opts.input)}`);
    }

    // A private directory with a random name, deleted after the export.
    const workDir = mkdtempSync(join(tmpdir(), "mermaid-export-"));
    let failed = 0;
    try {
      for (let i = 0; i < blocks.length; i++) {
        const tmpInput = join(workDir, `diagram-${i + 1}.mmd`);
        const outFile = join(outDir, `diagram-${i + 1}.${format}`);
        writeFileSync(tmpInput, blocks[i], "utf8");
        try {
          runMmdc(tmpInput, outFile, opts);
          if (!opts.quiet) console.log(`  ✓ ${basename(outFile)}`);
        } catch (error) {
          failed++;
          reportFailure(`diagram ${i + 1} of ${blocks.length}`, error);
        }
      }
    } finally {
      rmSync(workDir, { recursive: true, force: true });
    }
    if (failed) process.exit(1);
  } else {
    // Single .mmd file mode
    const outFile = outputExt ? opts.output : `${opts.output}.${format}`;
    mkdirSync(dirname(outFile), { recursive: true });
    opts.mmdc = resolveMmdc();
    try {
      runMmdc(opts.input, outFile, opts);
    } catch (error) {
      reportFailure(basename(opts.input), error);
      process.exit(1);
    }
    if (!opts.quiet) {
      console.log(`✓ ${basename(outFile)}`);
    }
  }
}

main();
