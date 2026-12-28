import type { CSSProperties } from 'react';
import { Heart, MessageCircle, Play, Sparkles } from 'lucide-react';
import './ambient.css';

const ICONS = [Heart, Play, MessageCircle, Sparkles];
const COLORS = ['#e8507a', '#7c5cff', '#0e9f8a', '#f08a24'];

const FLOATERS = [
  [4, 22, 24, -3], [13, 15, 31, -19], [22, 18, 27, -11], [34, 13, 35, -28],
  [48, 16, 29, -7], [61, 14, 33, -23], [72, 20, 26, -15], [83, 16, 30, -1],
  [91, 24, 23, -17], [96, 13, 37, -9],
];

export default function Ambient({ calm, party }: { calm: boolean; party: boolean }) {
  return (
    <>
      <div className={calm ? 'amb amb-calm' : 'amb'} aria-hidden="true">
        <i className="amb-light amb-pink" />
        <i className="amb-light amb-violet" />
        <i className="amb-light amb-teal" />
        <i className="amb-light amb-amber" />
        {FLOATERS.map(([left, size, dur, delay], n) => {
          const Icon = ICONS[n % ICONS.length];
          return (
            <span key={left} className="amb-float" style={{ left: `${left}%`, color: COLORS[n % COLORS.length], animationDuration: `${dur}s`, animationDelay: `${delay}s` }}>
              <Icon size={size} fill="currentColor" />
            </span>
          );
        })}
      </div>
      {party && (
        <div className="amb-party" aria-hidden="true">
          {Array.from({ length: 28 }, (_, n) => {
            const Icon = ICONS[n % ICONS.length];
            const style = { '--x': `${((n * 37) % 90) - 45}vw`, '--y': `${-30 - ((n * 23) % 55)}vh`, color: COLORS[n % COLORS.length], animationDelay: `${(n % 7) * 60}ms` } as CSSProperties;
            return <span key={n} style={style}><Icon size={14 + (n % 3) * 6} fill="currentColor" /></span>;
          })}
        </div>
      )}
    </>
  );
}
