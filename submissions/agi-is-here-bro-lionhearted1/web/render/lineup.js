// Review view for the character bases: sandbox.html?lineup  (optional &rank=0..4, &n=walkers per base)
// One column per base; each walker has a random skin and hair. Click anywhere to reshuffle.
import { BASES } from './looktables.js';
import { preloadLooks, lookTexture } from './looks.js';

export class LineupScene extends Phaser.Scene {
  constructor() { super('LineupScene'); }
  preload() { preloadLooks(this); }
  create() {
    const Q = new URLSearchParams(location.search), rank = +(Q.get('rank') || 0), n = +(Q.get('n') || 4);
    const colW = 40, top = 26, h = 150, W = BASES.length * colW;
    const Z = Math.max(1, Math.floor(Math.min(this.scale.width / (W + 8), this.scale.height / (h + 60))));
    this.cameras.main.setBackgroundColor('#5aa03f').setZoom(Z).centerOn(W / 2, top + h / 2 - 6);
    this.walkers = [];
    BASES.forEach((name, b) => {
      const x0 = b * colW;
      this.add.rectangle(x0 + colW / 2, top + h / 2, colW - 2, h, b % 2 ? 0x4f9238 : 0x56993c);
      this.add.text(x0 + colW / 2, top - 14, `${b}\n${name}`, { fontFamily: 'KenneyPixel, monospace', fontSize: '16px', align: 'center', color: '#fbf5e6', resolution: Z })
        .setOrigin(0.5, 0.5).setScale(0.5);
      for (let i = 0; i < n; i++) {
        const s = this.add.sprite(x0 + 8 + Math.random() * (colW - 16), top + 12 + Math.random() * (h - 24), '__DEFAULT');
        Object.assign(s, { b, x0, rank, dir: 'down', tx: s.x, ty: s.y, wait: Math.random() * 2 });
        this.reskin(s); this.walkers.push(s);
      }
    });
    this.input.on('pointerdown', () => this.walkers.forEach(s => this.reskin(s)));
  }
  reskin(s) {
    s.look = s.b + (((Math.random() * 256) | 0) << 8) + (((Math.random() * 256) | 0) << 16);
    s.setTexture(lookTexture(this, s.look, s.rank), 'down_0');
  }
  update(_, dt) {
    const sp = 30 * dt / 1000, top = 26, h = 150;
    for (const s of this.walkers) {
      if (s.wait > 0) { s.wait -= dt / 1000; s.setFrame(`${s.dir}_0`); continue; }
      const dx = s.tx - s.x, dy = s.ty - s.y, d = Math.hypot(dx, dy);
      if (d < 1) { s.wait = 0.5 + Math.random() * 2; s.tx = s.x0 + 8 + Math.random() * 24; s.ty = top + 12 + Math.random() * (h - 24); continue; }
      s.x += dx / d * Math.min(sp, d); s.y += dy / d * Math.min(sp, d); s.setDepth(s.y);
      s.dir = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 'right' : 'left') : (dy > 0 ? 'down' : 'up');
      s.setFrame(`${s.dir}_${(Math.floor(this.time.now / 150) % 4)}`);
    }
  }
}
