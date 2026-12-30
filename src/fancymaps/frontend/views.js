/* The "View" dropdown of the controls (fancymaps.View): layers, colours, popup columns, 3D and basemap at once. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const C = F.Controls.prototype;

  C.viewInfo = (info) => (info ? '<button type="button" class="fm-info" data-role="viewInfo" title="' + F.util.esc(F.t(info)) + '" style="margin-left:6px">i</button>' : '');
  C.viewText = function (info) {
    return info && this.state.infoOpen ? '<div data-role="viewText" class="fm-note">' + F.util.esc(F.t(info)) + '</div>' : '';
  };
  C.viewSection = function () {
    const views = this.options.views || [];
    if (!views.length) return '';
    const current = views[this.state.view || 0];
    if (current.choices) return this.choiceFields(views, current);
    return '<div class="fm-field"><label class="fm-title">' + F.util.esc(F.t('controls.view')) + this.viewInfo(current.info) + '</label><select data-role="view">' +
      F.util.options(views.map((v, i) => [String(i), F.t(v.label)]), String(this.state.view || 0)) + '</select>' + this.viewText(current.info) + '</div>';
  };
  /** One selector per title of the choices: buttons for up to three options, else a dropdown. */
  C.choiceFields = function (views, current) {
    const esc = F.util.esc;
    return current.choices.map((now, i) => {
      const labels = [...new Set(views.map((v) => v.choices[i].label))];
      const body = labels.length > 3
        ? '<select data-choice="' + i + '">' + F.util.options(labels.map((l) => [l, F.t(l)]), now.label) + '</select>'
        : '<div class="fm-seg" role="group">' + labels.map((l) => '<button type="button" data-choice="' + i + '" value="' + esc(l) + '" aria-pressed="' + (l === now.label) + '">' + esc(F.t(l)) + '</button>').join('') + '</div>';
      return '<div class="fm-field"><label class="fm-title">' + esc(F.t(now.title)) + (i ? '' : this.viewInfo(current.info)) + '</label>' + body + '</div>';
    }).join('') + this.viewText(current.info);
  };
  /** The view with option `label` for choice i that keeps most of the other choices. */
  C.pickChoice = function (i, label) {
    const views = this.options.views, now = views[this.state.view || 0].choices;
    const same = (v) => v.choices.filter((c, k) => k !== i && c.label === now[k].label).length;
    const fits = views.map((v, k) => k).filter((k) => views[k].choices[i].label === label);
    this.showView(fits.reduce((best, k) => (same(views[k]) > same(views[best]) ? k : best), fits[0]));
  };
  C.bindViews = function () {
    for (const node of this.element.querySelectorAll('[data-choice]')) {
      node.addEventListener(node.tagName === 'SELECT' ? 'change' : 'click', () => this.pickChoice(+node.dataset.choice, node.value));
    }
    this.onChange(['view'], (role, value) => this.showView(+value));
    const info = this.$('viewInfo');
    if (info) info.addEventListener('click', () => { this.state.infoOpen = !this.state.infoOpen; this.relabel(); });
  };
  /** Puts view i on the map. */
  C.showView = function (i) {
    const view = this.options.views[i], page = F.page, visible = new Set(view.visible);
    this.state.view = i;
    this.state.infoOpen = false;
    for (const shape of this.options.shapes || []) if (shape.key === page.first()) this.state.shape = visible.has(shape.key) ? shape.key : 'none';
    for (const o of this.options.overlays || []) o.on = visible.has(o.key);
    for (const name of page.layers()) {
      page.fix(name, null);
      page.setVisible(name, visible.has(name));
      page.popupColumns(name, (view.popup || {})[name]);
    }
    for (const [name, column] of Object.entries(view.color || {})) {
      if (column[0] === '#') page.fix(name, column);
      else if (this.paintsColumn(name, column)) this.state.color = column;
      else { this.remember(name, column); page.paint(name, column); }
    }
    if (view.threeD != null && this.options.threeD) F.view3d.set(this.map, this.options.threeD, view.threeD);
    if (view.basemap) {
      this.state.basemap = view.basemap;
      F.basemap.set(this.map, view.basemap);
      F.emit('basemap', view.basemap);
    }
    this.relabel();
    F.emit('page:namedview', view.label);
  };
  C.startViews = function () {
    const views = this.options.views || [];
    if (!views.length) return;
    F.page.views = views.map((v) => v.label);
    this.showView(0);
  };
})(window);
