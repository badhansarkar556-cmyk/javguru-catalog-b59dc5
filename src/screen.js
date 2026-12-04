'use strict';
// This is a conservative lexical screen, not evidence of safety or a substitute for review.
const blocked=/(\bchild(?:ren|s)?\b|minor|underage|teen|school|student|schoolgirl|schoolboy|classmate|classroom|pupil|juvenile|adolescent|\bkids?\b|little\s*(girl|boy|sister|brother)|loli|shota|幼|少女|少年|学生|学校|学園|高校|中学|小学校|未成年|児童|校生|교복|학생|고등학생|소녀|\b(?:teacher|tutor|uniform|college|campus|girl|boy|young|daughter|sister|brother|aunt|uncle|junior|rape|raped|forcing|forced|blackmail|drugged|drunk|unconscious|kidnap)\b|\b(?:age[sd]?|aged|aged-|age-|is-|is\s+)?(?:[0-9]|1[0-7])(?:-|\s+)(?:years?-old|year-old|yrs?-old|yo)\b)/iu;
function accept(s){if(typeof s!=='string')return false;let t=s.normalize('NFKC');try{t=decodeURIComponent(t)}catch{}return !blocked.test(t)}
module.exports={accept};
