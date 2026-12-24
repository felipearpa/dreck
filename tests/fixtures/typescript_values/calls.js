{ const v = m.lineRan; v(1); }
{ const v = m.threeRan; v(1); }
{ const v = m.lineIfRan; v(1); }
{ const v = m.threeIfRan; v(1); }
{ const v = m.shortOfTwoRan; v[0](1); }
{ const v = m.longOfTwoRan; v[1](1); }
{ const v = m.sameLineFirstRan; v[0](1); }
{ const v = m.nestedOuterRan; v(1); }
{ const v = m.objectOneRan; v.one(1); }
{ const v = m.objectTwoRan; v.two(1); }
{ const v = m.classFunctionRan; v[0](1); }
{ const v = m.classMethodRan; new v[1]().walk(1); }
{ const v = m.emptyRan; v(); }
{ const v = m.emptyRanBesideNever; v[0](); }
{ const v = m.emptyNeverBesideRan; v[1](1); }
{ const v = m.directRan; v(1); }
{ const v = m.directThreeRan; v(1); }
{ const v = m.belowRan; v(1); }
{ const v = m.functionRan; v(1); }
{ const v = m.defaultRan; v(1, 1); }
{ const v = m.creationIfRan; v(1); }
{ const v = m.creationIfThreeRan; v(1); }
{ const v = m.chainFirstRan; v; }
{ const v = m.closeOpenFirstRan; v[0](1); }
{ const v = m.closeOpenSecondRan; v[1](1); }
{ const v = m.afterRan; v[0](1); }
{ const v = m.loopRan; v([1, 2]); }
{ const v = m.bodyBelowRan; v(1); }
{ const v = m.innerLineOuterRan; v(); }
{ const v = m.namedRan; v(1); }
const box = new m.Box();
{ const v = box.fieldLineRan; v(1); }
{ const v = m.Statics.staticLineRan; v(1); }
{ const v = box.fieldThreeRan; v(1); }
{ const v = m.Statics.staticThreeRan; v(1); }
{ const v = box.fieldShortOfTwoRan; v[0](1); }
{ const v = m.Statics.staticShortOfTwoRan; v[0](1); }
{ const v = box.fieldObjectTwoRan; v.two(1); }
{ const v = m.Statics.staticObjectTwoRan; v.two(1); }
{ const v = box.fieldClassMethodRan; new v[1]().walk(1); }
{ const v = m.Statics.staticClassMethodRan; new v[1]().walk(1); }
{ const v = box.fieldEmptyRan; v(); }
{ const v = m.Statics.staticEmptyRan; v(); }
{ const v = box.fieldDirectThreeRan; v(1); }
{ const v = m.Statics.staticDirectThreeRan; v(1); }
{ const v = box.fieldBelowRan; v(1); }
{ const v = m.Statics.staticBelowRan; v(1); }
{ const v = box.fieldCreationIfRan; v(1); }
{ const v = m.Statics.staticCreationIfRan; v(1); }
{ const v = box.fieldAfterRan; v[0](1); }
{ const v = m.Statics.staticAfterRan; v[0](1); }
m.Pick.prototype.flag = true; const p = new m.Pick(); m.Pick.prototype.flag = false; new m.Pick(); p.holdRan();
m.pair(); m.ownBranchRan(1); m.loweredRan(1); m.genericRan(1); m.asyncRan(1); m.getterRan.size; m.castRan(1);
m.configRan.handler(1); m.inlinePort.handler(1); m.halfRan.both(0); m.halfRan.both(1); m.classFieldsRan[0](); m.multiParams(1); m.plainIfLine(1);
m.Unborn.middleRan();
for (const v of [m.besideNever, m.besideThrew, m.besideEmptyNever, m.besideEmptyRan, m.besideDefaultNever, m.besideCreationNever]) { v.pick(0); v.pick(1); }
try { m.besideThrew.save(null); } catch {}
m.besideRan.save(1); m.besideEmptyRan.stop(); m.besideCloseOpenNever[1](0); m.besideCloseOpenNever[1](1);
