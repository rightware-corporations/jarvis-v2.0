const paths={
'mic':'M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0Z M6 10v2a6 6 0 0 0 12 0v-2 M12 18v4 M8 22h8',
'chat':'M4 4h16v12H9l-5 4Z M8 9h8 M8 12h5',
'◈':'M12 2 22 12 12 22 2 12Z M12 7l5 5-5 5-5-5Z',
'▤':'M3 5h7l2 2h9v13H3Z M3 9h18',
'◎':'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0 M3 12h18 M12 3c5 5 5 13 0 18-5-5-5-13 0-18',
'⌘':'M4 4h6v6H4Z M14 4h6v6h-6Z M4 14h6v6H4Z M14 14h6v6h-6Z M10 7h4 M7 10v4 M17 10v4 M10 17h4',
'◉':'M12 3c-3-2-7 1-7 4-3 1-4 5-2 7-1 4 4 7 9 7 5 0 10-3 9-7 2-2 1-6-2-7 0-3-4-6-7-4 M12 3v18 M5 7l3 2 M19 7l-3 2 M3 14l5-1 M21 14l-5-1',
'▦':'M3 3h7v7H3Z M14 3h7v7h-7Z M3 14h7v7H3Z M14 14h7v7h-7Z',
'⚙':'M12 8a4 4 0 1 1 0 8 4 4 0 0 1 0-8 M12 2v4 M12 18v4 M2 12h4 M18 12h4 M5 5l3 3 M16 16l3 3 M19 5l-3 3 M8 16l-3 3',
'▧':'M5 3h10l4 4v14H5Z M14 3v5h5 M8 12h8 M8 16h8',
'◇':'M3 18l6-7 4 3 8-10 M16 4h5v5',
'≋':'M2 12h3l3-7 4 14 4-12 3 5h3',
'focus':'M9 3H3v6 M15 3h6v6 M21 15v6h-6 M9 21H3v-6',
'close':'M6 6l12 12 M18 6 6 18',
'expand':'M9 3H3v6 M15 3h6v6 M21 15v6h-6 M9 21H3v-6'
};
export function createIcon(key){
 const ns='http://www.w3.org/2000/svg',s=document.createElementNS(ns,'svg');
 s.setAttribute('viewBox','0 0 24 24');s.setAttribute('class','nav-icon');s.setAttribute('aria-hidden','true');s.setAttribute('focusable','false');
 const p=document.createElementNS(ns,'path');p.setAttribute('d',paths[key]||paths['◈']);p.setAttribute('fill','none');p.setAttribute('stroke','currentColor');p.setAttribute('stroke-width','1.45');p.setAttribute('stroke-linecap','round');p.setAttribute('stroke-linejoin','round');s.append(p);return s
}
