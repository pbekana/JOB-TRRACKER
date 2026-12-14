'use strict';

const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const rootDir = path.resolve(__dirname, '../../..');
const i18nPath = path.join(rootDir, 'src/main/resources/static/js/i18n.js');
const i18nCode = fs.readFileSync(i18nPath, 'utf8');

function createStorage() {
    const store = new Map();
    return {
        getItem: k => (store.has(k) ? store.get(k) : null),
        setItem: (k, v) => store.set(k, String(v)),
        removeItem: k => store.delete(k)
    };
}

function loadI18n() {
    const storage = createStorage();
    const events = [];
    const domNodes = [];
    const context = {
        Intl,
        Date,
        RegExp,
        CustomEvent: function (name, opts) {
            return { type: name, detail: opts ? opts.detail : undefined };
        },
        localStorage: storage,
        window: {
            dispatchEvent: ev => events.push(ev)
        },
        document: {
            documentElement: { lang: 'en' },
            body: null,
            addEventListener: () => {},
            getElementById: () => null,
            querySelectorAll: () => domNodes
        }
    };
    context.window.window = context.window;
    vm.runInNewContext(i18nCode, context);
    return { jtI18n: context.window.jtI18n, storage, events, context };
}

// 1. Check 100% key parity across en and es + extract keys
const enMatch = i18nCode.match(/DICT\s*=\s*\{([\s\S]*?)\n\s*\};\s*\n\s*function normalizeLang/);
assert(enMatch, 'Could not locate DICT object in i18n.js');
const dictContext = {};
vm.runInNewContext('var DICT = {' + enMatch[1] + '};', dictContext);
const DICT = dictContext.DICT;
assert(DICT.en && DICT.es, 'Both en and es dictionaries must exist');

function flattenKeys(obj, prefix = '') {
    let keys = [];
    for (const k of Object.keys(obj)) {
        const full = prefix ? `${prefix}.${k}` : k;
        if (obj[k] && typeof obj[k] === 'object' && !Array.isArray(obj[k])) {
            keys.push(...flattenKeys(obj[k], full));
        } else {
            keys.push(full);
        }
    }
    return new Set(keys);
}

const enKeys = flattenKeys(DICT.en);
const esKeys = flattenKeys(DICT.es);
const missingInEs = [...enKeys].filter(k => !esKeys.has(k));
const missingInEn = [...esKeys].filter(k => !enKeys.has(k));
assert.deepStrictEqual(missingInEs, [], `Missing Spanish translations: ${missingInEs.join(', ')}`);
assert.deepStrictEqual(missingInEn, [], `Extra Spanish keys not in English: ${missingInEn.join(', ')}`);

// 2. Verify all data-i18n* and jtI18n.t() keys referenced in templates & scripts exist in DICT
const templateDir = path.join(rootDir, 'src/main/resources/templates');
function listFilesRec(dir, extFilter) {
    let out = [];
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
        const p = path.join(dir, entry.name);
        if (entry.isDirectory()) out = out.concat(listFilesRec(p, extFilter));
        else if (p.endsWith(extFilter)) out.push(p);
    }
    return out;
}

const htmlFiles = listFilesRec(templateDir, '.html');
const missingTemplateKeys = [];
for (const file of htmlFiles) {
    const content = fs.readFileSync(file, 'utf8');
    for (const m of content.matchAll(/data-i18n(?:-[a-z]+)?="([^"]+)"/g)) {
        if (!enKeys.has(m[1])) missingTemplateKeys.push(`${path.basename(file)}: ${m[1]}`);
    }
    for (const m of content.matchAll(/data-page-title-i18n="([^"]+)"/g)) {
        if (!enKeys.has(m[1])) missingTemplateKeys.push(`${path.basename(file)} title: ${m[1]}`);
    }
}
assert.deepStrictEqual(missingTemplateKeys, [], `Missing template i18n keys: ${missingTemplateKeys.join('; ')}`);

const jsDir = path.join(rootDir, 'src/main/resources/static/js');
const jsFiles = listFilesRec(jsDir, '.js').concat([path.join(templateDir, 'Settings.html')]);
const missingJsKeys = [];
for (const file of jsFiles) {
    if (file.endsWith('i18n.js')) continue;
    const content = fs.readFileSync(file, 'utf8');
    for (const m of content.matchAll(/(?:jtI18n\.t|tr)\(\s*['"]([a-zA-Z0-9_.]+)['"]/g)) {
        if (!enKeys.has(m[1])) missingJsKeys.push(`${path.basename(file)}: ${m[1]}`);
    }
}
assert.deepStrictEqual(missingJsKeys, [], `Missing JS i18n keys: ${missingJsKeys.join('; ')}`);

// 3. Test runtime formatting and language switching behavior
const { jtI18n, storage, events, context } = loadI18n();
assert.strictEqual(jtI18n.getLanguage(), 'en');
assert.strictEqual(jtI18n.statusLabel('INTERVIEWING'), 'Interviewing');
assert.strictEqual(jtI18n.timelineEventTitle('APPLICATION_SUBMITTED'), 'Application Submitted');
assert.match(jtI18n.formatDate('2026-06-15'), /June\s+15,\s+2026/);

jtI18n.setLanguage('es');
assert.strictEqual(jtI18n.getLanguage(), 'es');
assert.strictEqual(storage.getItem('jt_lang'), 'es');
assert.strictEqual(storage.getItem('language'), 'es');
assert.strictEqual(context.document.documentElement.lang, 'es');
assert.strictEqual(jtI18n.statusLabel('INTERVIEWING'), 'En entrevista');
assert.strictEqual(jtI18n.timelineEventTitle('APPLICATION_SUBMITTED'), 'Solicitud enviada');
assert.strictEqual(jtI18n.timelineEventTitle('OFFER_ACCEPTED'), 'Oferta aceptada');
assert.match(jtI18n.formatDate('2026-06-15'), /junio/i);
assert.strictEqual(events.length, 1);
assert.strictEqual(events[0].type, 'jt:languagechange');
assert.strictEqual(events[0].detail.language, 'es');

// 4. Verify syncFromUser applies DB user preferences
jtI18n.syncFromUser({ preferredLanguage: 'en', timezone: 'America/New_York' });
assert.strictEqual(jtI18n.getLanguage(), 'en');
assert.strictEqual(jtI18n.getTimezone(), 'America/New_York');
assert.strictEqual(jtI18n.t('dashboard.welcomeBack', { email: 'a@b.com' }), 'Welcome back, a@b.com');

// 5. Verify no broken image/css/js paths referenced in HTML
const staticRoot = path.join(rootDir, 'src/main/resources/static');
const missingStaticRefs = [];
for (const file of htmlFiles) {
    const content = fs.readFileSync(file, 'utf8');
    for (const m of content.matchAll(/(?:src|href)="(?:@\{)?(\/(?:css|js|images)\/[^"}]+)/g)) {
        const rel = decodeURIComponent(m[1]).replace(/^\//, '');
        if (!fs.existsSync(path.join(staticRoot, rel))) {
            missingStaticRefs.push(`${path.basename(file)}: ${m[1]}`);
        }
    }
}
assert.deepStrictEqual(missingStaticRefs, [], `Missing static assets referenced in templates: ${missingStaticRefs.join('; ')}`);

console.log(`PASSED: ${enKeys.size} i18n keys verified across en/es, ${htmlFiles.length} HTML templates verified, static assets verified.`);
