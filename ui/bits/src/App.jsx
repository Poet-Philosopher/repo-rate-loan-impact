import { useEffect, useRef, useState } from 'react';
import BlurText from './bits/BlurText.jsx';
import CountUp from './bits/CountUp.jsx';
import SpotlightCard from './bits/SpotlightCard.jsx';
import { Streamlit } from './streamlit.js';

const Mark = () => (
  <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true">
    <rect width="28" height="28" rx="7" fill="var(--ink)" />
    <circle cx="10" cy="10" r="2.6" fill="none" stroke="#fff" strokeWidth="1.6" />
    <circle cx="18" cy="18" r="2.6" fill="none" stroke="#fff" strokeWidth="1.6" />
    <path d="M19 8.5 9 19.5" stroke="#fff" strokeWidth="1.6" strokeLinecap="round" />
  </svg>
);

const Arrow = ({ dir }) =>
  dir === 'none' ? null : (
    <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true" className="arrow">
      <path d={dir === 'up' ? 'M5 1.5 9 8H1z' : 'M5 8.5 1 2h8z'} fill="currentColor" />
    </svg>
  );

function Header({ brand, headline, tagline, meta, links }) {
  return (
    <>
      <header className="top">
        <div className="brand">
          <Mark />
          <span>{brand}</span>
        </div>
        <nav aria-label="Project links">
          {links.map(link => (
            <a key={link.label} href={link.href} target="_blank" rel="noreferrer">
              {link.label}
            </a>
          ))}
        </nav>
      </header>
      <section className="intro">
        <BlurText
          text={headline}
          className="headline"
          trigger="load"
          animateBy="words"
          direction="top"
          delay={70}
          stepDuration={0.4}
          blur={8}
          distance={22}
        />
        <p className="lede">{tagline}</p>
        <p className="meta">{meta}</p>
      </section>
    </>
  );
}

function Figure({ item, featured }) {
  if (item.value === null || item.value === undefined) {
    return <span className="value">{item.text}</span>;
  }
  return (
    <CountUp
      className="value"
      to={item.value}
      from={0}
      duration={featured ? 1.3 : 1}
      decimals={item.decimals ?? 0}
      prefix={item.prefix ?? ''}
      suffix={item.suffix ?? ''}
      separator={item.indian ? ',' : ''}
      indian={Boolean(item.indian)}
      easing="expo"
    />
  );
}

function Cards({ items }) {
  const columns = items.map(item => (item.featured ? '1.4fr' : '1fr')).join(' ');
  return (
    <div className="cards" style={{ '--cols': columns }}>
      {items.map((item, index) => (
        <SpotlightCard
          key={`${index}-${item.label}`}
          theme="light"
          className={`card${item.featured ? ' featured' : ''}`}
          spotlightColor="#18181b"
          intensity={0.1}
          spotlightSize={220}
          borderGlow={0.35}
          flare={false}
        >
          <div className="label">{item.label}</div>
          <Figure item={item} featured={item.featured} />
          {item.sub ? <div className="sub">{item.sub}</div> : null}
          {item.delta ? (
            <div className={`delta ${item.delta.tone}`}>
              <Arrow dir={item.delta.dir} />
              <span>{item.delta.text}</span>
            </div>
          ) : null}
        </SpotlightCard>
      ))}
    </div>
  );
}

export default function App() {
  const [args, setArgs] = useState(null);
  const rootRef = useRef(null);

  useEffect(() => {
    const off = Streamlit.onRender(setArgs);
    Streamlit.ready();
    return off;
  }, []);

  useEffect(() => {
    const el = rootRef.current;
    if (!el) return undefined;
    const report = () => Streamlit.setHeight(Math.ceil(el.getBoundingClientRect().height) + 2);
    const observer = new ResizeObserver(report);
    observer.observe(el);
    report();
    return () => observer.disconnect();
  }, [args]);

  if (!args) return null;
  return (
    <div ref={rootRef} className="root">
      {args.kind === 'header' ? <Header {...args} /> : <Cards items={args.items || []} />}
    </div>
  );
}
