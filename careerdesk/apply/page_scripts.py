"""The scripts the form reader runs inside an application page (browser.py): they only read, never type or click.

    LABEL_JS   a field's own label: its <label>, the label around it, aria-labelledby, aria-label, placeholder, name
    FIELD_JS   a field's kind, group name and own label, and for a radio or checkbox the question its group asks
    GROUP_JS   the text of the section around a file input, which says which document it wants
"""

# The label of each field, as a person sees it: its own label, aria-label, or placeholder.
LABEL_JS = """el => {
  const byId = el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
  const around = el.closest('label');
  const named = el.getAttribute('aria-labelledby');
  const text = (byId && byId.innerText) || (around && around.innerText) ||
    (named && named.split(' ').map(id => (document.getElementById(id) || {}).innerText || '').join(' ')) ||
    el.getAttribute('aria-label') || el.placeholder || el.name || el.id || '';
  return text.replace(/\\s+/g, ' ').trim().slice(0, 200);
}"""


# A field as the form reader sees it: its kind, group name, own label, and for a radio or checkbox the question its
# group asks (fields.form_labels turns these into questions). The group's question: its fieldset's legend, its
# ARIA label, or else the smallest section holding all the group's options, with the options' own labels removed.
FIELD_JS = """el => {
  const clean = t => (t || '').replace(/\\s+/g, ' ').trim();
  const own = e => {
    const byId = e.id && document.querySelector(`label[for="${CSS.escape(e.id)}"]`);
    return clean((byId && byId.innerText) || (e.closest('label') || {}).innerText || e.getAttribute('aria-label') || '');
  };
  const kind = (el.type || el.tagName).toLowerCase();
  const out = { kind, name: el.name || '', label: (""" + LABEL_JS + """)(el), question: '' };
  if (kind !== 'radio' && kind !== 'checkbox') return out;
  const legend = el.closest('fieldset') && el.closest('fieldset').querySelector('legend');
  const group = el.closest('[role=radiogroup],[role=group]');
  const named = group && group.getAttribute('aria-labelledby');
  let question = clean(legend && legend.innerText) || clean(group && group.getAttribute('aria-label')) ||
    clean(named && named.split(' ').map(id => (document.getElementById(id) || {}).innerText || '').join(' '));
  if (!question && el.name) {
    const same = [...document.querySelectorAll(`input[name="${CSS.escape(el.name)}"]`)];
    let node = el.parentElement;
    for (let i = 0; node && i < 6 && !question; i++, node = node.parentElement) {
      if (!same.every(o => node.contains(o))) continue;
      let text = clean(node.innerText);
      same.map(own).filter(Boolean).forEach(t => { text = text.replace(t, ' '); });
      question = clean(text);
    }
  }
  out.question = question.slice(0, 200);
  return out;
}"""


# The text of the nearest section around a field that names a document: Greenhouse's newer forms label
# the file input with its button ("Attach") and put "Resume/CV" or "Cover Letter" in the section heading.
GROUP_JS = """el => {
  let node = el.parentElement;
  for (let i = 0; node && i < 4; i++, node = node.parentElement) {
    const text = (node.innerText || '').replace(/\\s+/g, ' ').trim();
    if (/resume|résumé|\\bcv\\b|cover letter/i.test(text)) return text.slice(0, 200);
  }
  return '';
}"""
