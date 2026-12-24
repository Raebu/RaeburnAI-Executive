'use client';

import { type FormEvent, useState } from 'react';

type Signal = { title: string; summary: string; priority: string };
type Briefing = {
  executive_summary: string;
  data_source: string;
  summary_source: string;
  risks: Signal[];
  sales: Signal[];
  suggested_actions: { title: string; rationale: string; priority: string }[];
};

const priorities = ['urgent', 'high', 'medium', 'low'];

// One item per line, "priority: what is happening". Unprefixed lines are treated as medium.
function signals(text: string) {
  return text
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)
    .slice(0, 50)
    .map((line) => {
      const match = /^(\w+)\s*:\s*(.+)$/.exec(line);
      const known = match && priorities.includes(match[1].toLowerCase());
      const summary = known ? match[2] : line;
      return { title: summary.slice(0, 120), summary, priority: known ? match[1].toLowerCase() : 'medium', confidence: 1 };
    });
}

function List({ title, items }: { title: string; items: { title: string; priority: string }[] }) {
  return (
    <article className="card">
      <h2>{title}</h2>
      {items.length ? (
        <ul>{items.map((item, index) => <li key={index}>{item.priority}: {item.title}</li>)}</ul>
      ) : (
        <p>Nothing supplied.</p>
      )}
    </article>
  );
}

export default function Home() {
  const [briefing, setBriefing] = useState<Briefing | null>(null);
  const [status, setStatus] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const value = (name: string) => String(form.get(name) ?? '');
    setBusy(true);
    setStatus('Preparing your briefing…');
    try {
      const response = await fetch('/api/briefing', {
        method: 'POST',
        headers: { 'content-type': 'application/json', 'x-api-key': value('key') },
        body: JSON.stringify({
          organisation: value('organisation'),
          data: { risks: signals(value('risks')), sales: signals(value('sales')) }
        })
      });
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Request rejected');
      setBriefing(result);
      setStatus('Briefing ready.');
    } catch (error) {
      setStatus(`Could not prepare the briefing: ${error instanceof Error ? error.message : 'unknown error'}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="shell">
      <section className="hero">
        <p className="eyebrow">RaeburnAI Executive</p>
        <h1>Today&apos;s briefing</h1>
        <p className="lede">Enter what is on your desk. Nothing is made up: actions come only from what you supply.</p>
      </section>
      <form className="card form" onSubmit={submit}>
        <label htmlFor="key">Access key</label>
        <input id="key" name="key" type="password" autoComplete="current-password" required />
        <label htmlFor="organisation">Organisation</label>
        <input id="organisation" name="organisation" required maxLength={120} />
        <label htmlFor="risks">Risks, one per line (for example “high: contract renewal due”)</label>
        <textarea id="risks" name="risks" rows={4} />
        <label htmlFor="sales">Sales, one per line</label>
        <textarea id="sales" name="sales" rows={4} />
        <button type="submit" disabled={busy}>Prepare briefing</button>
        <p role="status" aria-live="polite">{status}</p>
      </form>
      {briefing && (
        <section className="dashboard" aria-label="Briefing">
          <article className="card">
            <h2>Summary{briefing.summary_source === 'model' ? ' (AI draft, please check)' : ''}</h2>
            <p>{briefing.executive_summary}</p>
          </article>
          <List title="Risks" items={briefing.risks} />
          <List title="Sales" items={briefing.sales} />
          <List title="Suggested actions" items={briefing.suggested_actions} />
        </section>
      )}
    </main>
  );
}
