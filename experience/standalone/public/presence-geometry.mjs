/* Deterministic projected filament geometry. Local visual only. */
export function geometry(index,count,phase,tiltX=0,tiltY=0){
 const k=index/(count-1),pts=[],steps=96;
 const ax=.22+tiltY*.19,ay=-.14+tiltX*.23;
 for(let j=0;j<=steps;j++){
  const t=j/steps*Math.PI*2;
  const radius=131*(.79+.24*k)*(1+.14*Math.sin(3*t+k*3.1+phase)+.055*Math.cos(5*t-2*k+phase*.8));
  const x=Math.cos(t)*radius+12*Math.sin(2*t+k);
  const y=Math.sin(t)*radius*.53+11*Math.cos(3*t+k);
  const z=24*Math.sin(2*t+k*4+phase*.65)+18*Math.cos(t-k*2);
  const yy=y*Math.cos(ax)-z*Math.sin(ax),zz=y*Math.sin(ax)+z*Math.cos(ax);
  const xx=x*Math.cos(ay)+zz*Math.sin(ay),depth=-x*Math.sin(ay)+zz*Math.cos(ay);
  const scale=520/(520-depth);
  pts.push((j===0?'M':'L')+(250+xx*scale).toFixed(2)+' '+(145+yy*scale).toFixed(2));
 }
 return pts.join(' ')+' Z';
}
