#!/usr/bin/env node

const fs = require('fs');
const path = require('path');

// Determine destination directory. Default to .agents/skills/odoo-dev-superskill in the current working directory
const cwd = process.cwd();
const destDir = path.join(cwd, '.agents', 'skills', 'odoo-dev-superskill');

// Get the directory of the installed npm package
const packageDir = path.resolve(__dirname, '..');

console.log(`\n🚀 Installing odoo-dev-superskill...`);

const itemsToCopy = [
  'SKILL.md',
  'README.md',
  'LICENSE',
  'skill-manifest.json',
  'pyproject.toml',
  'src',
  'bin',
  'references',
  'scripts',
  'templates',
];

function shouldCopy(srcPath, item) {
  const parts = srcPath.split(path.sep);
  const base = path.basename(srcPath);
  if (parts.includes('__pycache__')) {
    return false;
  }
  if (parts.some((part) => part.endsWith('.egg-info'))) {
    return false;
  }
  if (base === '.DS_Store' || base.endsWith('.pyc') || base.endsWith('.pyo')) {
    return false;
  }
  // Wheel builds may leave packaged skill data under src/odoo_superskill/data.
  // Keep templates/data; skip only that inner package data directory.
  if (item === 'src' && base === 'data' && parts.includes('odoo_superskill')) {
    return false;
  }
  return true;
}

try {
  // Ensure the destination directory exists
  if (!fs.existsSync(destDir)) {
    fs.mkdirSync(destDir, { recursive: true });
  }

  itemsToCopy.forEach((item) => {
    const srcPath = path.join(packageDir, item);
    const destPath = path.join(destDir, item);

    if (fs.existsSync(srcPath)) {
      const stat = fs.statSync(srcPath);
      if (stat.isDirectory() && fs.existsSync(destPath)) {
        fs.rmSync(destPath, { recursive: true, force: true });
      }
      fs.cpSync(srcPath, destPath, {
        recursive: true,
        filter: (source) => shouldCopy(source, item),
      });
      console.log(`✅ Copied ${item}`);
    } else {
      console.warn(`⚠️ Warning: ${item} not found in package directory.`);
    }
  });

  console.log(`\n🎉 Successfully installed odoo-dev-superskill to:`);
  console.log(`   ${destDir}`);
  console.log(`\nYour AI Agent is now equipped with the ultimate Odoo OCA development skill.`);
  console.log(`Start a conversation with your agent and mention 'Odoo' or '__manifest__.py' to trigger it.\n`);

} catch (error) {
  console.error(`\n❌ Error installing odoo-dev-superskill:`, error.message);
  process.exit(1);
}
