import { hhmm } from "./api.js";

const FROM = 8 * 60;
const TO = 21 * 60;
const pct = (m) => ((Math.min(Math.max(m, FROM), TO) - FROM) / (TO - FROM)) * 100;

/** One day drawn to scale: visits, travel, buffers, waits and lunch on a single time axis. */
export default function DayRuler({ day, limit, active, onPick }) {
  const flagged = new Set(day.warnings.length ? day.stops.map((s) => s.place.id) : []);
  const ticks = [];
  for (let h = 8; h <= 21; h += 2) ticks.push(h * 60);

  return (
    <div className="ruler" role="img" aria-label={`Day ${day.day} timeline from ${hhmm(day.metrics.day_start)} to ${hhmm(day.metrics.day_end)}`}>
      <div className="ruler-track">
        {ticks.map((t) => (
          <span key={t} className="tick" style={{ left: `${pct(t)}%` }}>
            <i>{hhmm(t)}</i>
          </span>
        ))}
        <span className="limit" style={{ left: `${pct(limit)}%` }} title={`Your day should end by ${hhmm(limit)}`} />

        {day.lunch && (
          <span
            className="seg lunch"
            style={{ left: `${pct(day.lunch.start)}%`, width: `${pct(day.lunch.end) - pct(day.lunch.start)}%` }}
            title={`Lunch ${hhmm(day.lunch.start)}`}
          >
            lunch
          </span>
        )}

        {day.stops.map((s, i) => {
          const prevEnd = i === 0 ? null : day.stops[i - 1].depart;
          return (
            <span key={s.place.id}>
              {s.leg_before && (
                <span
                  className="seg travel"
                  style={{ left: `${pct(s.arrive - s.leg_before.minutes)}%`, width: `${pct(s.arrive) - pct(s.arrive - s.leg_before.minutes)}%` }}
                  title={`${s.leg_before.minutes} min travel`}
                />
              )}
              {s.wait > 0 && (
                <span
                  className="seg wait"
                  style={{ left: `${pct(s.arrive)}%`, width: `${pct(s.start) - pct(s.arrive)}%` }}
                  title={`${s.wait} min wait until it opens`}
                />
              )}
              {prevEnd !== null && s.leg_before && day.stops[i - 1].buffer_after > 0 && (
                <span
                  className="seg buffer"
                  style={{ left: `${pct(prevEnd)}%`, width: `${pct(prevEnd + day.stops[i - 1].buffer_after) - pct(prevEnd)}%` }}
                  title={`${day.stops[i - 1].buffer_after} min rest`}
                />
              )}
              <button
                type="button"
                className={`seg visit ${active === s.place.id ? "is-active" : ""} ${flagged.has(s.place.id) && day.warnings.some((w) => w.includes(s.place.name)) ? "is-flagged" : ""}`}
                style={{ left: `${pct(s.start)}%`, width: `${pct(s.depart) - pct(s.start)}%`, "--i": i }}
                onClick={() => onPick(s.place.id)}
                aria-label={`${s.place.name}, ${hhmm(s.start)} to ${hhmm(s.depart)}`}
              >
                <span>{i + 1}</span>
              </button>
            </span>
          );
        })}
      </div>
      <ul className="legend" aria-hidden="true">
        <li><i className="k visit" /> visit</li>
        <li><i className="k travel" /> travel</li>
        <li><i className="k buffer" /> rest buffer</li>
        <li><i className="k wait" /> waiting</li>
        <li><i className="k limit" /> your day limit</li>
      </ul>
    </div>
  );
}
