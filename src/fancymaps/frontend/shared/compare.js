/* Functions of the panels shared by every map (globals: pages call them by these names). */
//__PART 0
function __ctl(prefix, name) { return document.getElementById(prefix + name); }
//__PART 1
function __hasOption(el, value) { return [].some.call(el.options, function(o) { return o.value === value; }); }
//__PART 2
var __SIDES = ['#2a6fdb', '#e07b1a'];   // the area on show and the one it is compared with
//__PART 3
function __swatch(i, label) { return '<span style="display:inline-flex;align-items:center;gap:5px;min-width:0;"><i style="flex:none;width:11px;height:11px;border-radius:3px;background:' + __SIDES[i] + ';"></i><span>' + label + '</span></span>'; }
