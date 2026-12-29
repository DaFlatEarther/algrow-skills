// props.js - things and small effects as actors: S.actor('cup', ..), S.actor('steam', ..). Your own things: things/NAME.js or people/NAME.js in the film folder, same shape
import { cup } from './p/cup.js'; import { torch, torchLamp } from './p/torch.js'; import { crumbs, dust, steam, breath, splash, rings } from './p/air.js';
import * as kit from './p/kit.js';
export const things = { cup, torch, crumbs, dust, steam, breath, splash, rings };
if (typeof window !== 'undefined') window.PROPS = { torchLamp }; export { kit };
