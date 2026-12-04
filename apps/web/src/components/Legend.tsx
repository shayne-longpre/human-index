import { changeColors, rangeWidths, flipColor } from '../scoreMap';
import { boundsColor, conditionCategoryColor } from '../conditionColors';
import type { PublishedMetric } from '@atlas/contracts';
import { metricView } from '../metricViews';

interface LegendProps {
  metric: PublishedMetric;
  unavailable?: boolean;
  surface?: boolean;
  hasBounds?: boolean;
  partial?: boolean;
  flips?: boolean;
  robustness?: boolean;
}

export function Legend({ metric, unavailable = false, surface = false, hasBounds = false, partial, flips, robustness }: LegendProps) {
  const view = metricView(metric);
  if (metric.id.startsWith('condition:') && metric.category_labels && !metric.display_scale.fixed_domain) return (
    <div className="legend" aria-label="Source categories, no welfare ranking"><div className="legend-heading">{metric.label}</div>
      <div className="condition-category-key">{Object.entries(metric.category_labels).map(([code,label]) => <span key={code}><i style={{backgroundColor:`rgb(${conditionCategoryColor(code,metric.category_labels!).slice(0,3).join(',')})`}} />{label}</span>)}</div>
      <div className="legend-unknown">Gray: unknown, uncoded, uncertain, disputed or multiple records. Colors are source categories, not scores.</div>
    </div>
  );
  if (surface) {
    return (
      <div className="legend" aria-label="Modeled people per one-degree population bin, fixed logarithmic scale">
        <div className="legend-heading"><span>Color: people / 1° bin</span><span>log</span></div>
        <div className="legend-ramp legend-surface" aria-hidden="true" />
        <div className="legend-labels"><span>1</span><span>1k</span><span>1m</span><span>10m+</span></div>
        <div className="legend-unknown">Height: people/km² of full bin · fixed log scale. Zoom in for gray source-covered zero dots. Blank: no source coverage.</div>
      </div>
    );
  }
  if (unavailable) {
    return (
      <div className="legend legend-unavailable" aria-label="No spatial population allocation for this date">
        <div className="legend-heading"><span>Population</span><span>global only</span></div>
        <p>No territorial population colors are shown. Historical borders are independent context.</p>
      </div>
    );
  }
  return (
    <div className="legend" aria-label={view.legendAria}>
      <div className="legend-heading">
        <span>{metric.label}</span>
        <span>{metric.aggregation_kind === 'population_total' ? 'log scale' : metric.id === 'condition:hyde_urban' ? 'people / 1° bin · log' : metric.unit}</span>
      </div>
      {robustness ? <div className="condition-category-key">{Object.entries(changeColors).map(([label,color]) =>
        <span key={label}><i style={{backgroundColor:'rgb('+color.slice(0,3).join(',')+')'}} />{label}</span>)}
        <small>Clear changes reach 0.5 points under every test.</small></div> : <>
      <div className={`legend-ramp ${view.legendClass}`} aria-hidden="true" />
      <div className="legend-labels">
        {view.legendLabels.map((label) => <span key={label}>{label}</span>)}
      </div>
      </>}
      {partial && <>
        <div className="legend-unknown">Partial score range · width in points</div>
        <div className="range-width-key">{rangeWidths.slice().reverse().map(band => (
          <span key={band.minimum}><i style={{backgroundColor: 'rgb('+band.color.slice(0,3).join(',')+')'}}/>{band.label}</span>
        ))}</div>
      </>}
      {flips && <div className="legend-unknown"><i className="unknown-swatch" style={{border: '2px solid rgb('+flipColor.slice(0,3).join(',')+')'}}/>Direction flips with pillar weights</div>}
      {hasBounds && <div className="legend-unknown">
        <span className="unknown-swatch" aria-hidden="true" style={{background: `rgb(${boundsColor.slice(0,3).join(',')})`}}/>
        Reported bounds only
      </div>}
      <div className="legend-unknown">
        <span className="unknown-swatch" aria-hidden="true" />
        {metric.id === 'condition:hyde_urban' ? 'Gray: source-covered zero · blank: no coverage' : 'Unknown or unmapped'}
      </div>
    </div>
  );
}
