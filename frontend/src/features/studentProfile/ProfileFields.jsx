import { useId } from 'react'
import { choicesFor, errorText } from './fields.js'

const addClass = 'button button--secondary button--small'

function Text({ label, value, onChange, max, multiline }) {
  const Control = multiline ? 'textarea' : 'input'
  return (
    <label className="student-field">
      <span>{label}</span>
      <Control maxLength={max} value={value} onChange={(event) => onChange(event.target.value)} />
    </label>
  )
}

function Choice({ label, value, choices, onChange }) {
  return (
    <label className="student-field">
      <span>{label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="">Select an option</option>
        {choices.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
      </select>
    </label>
  )
}

function ListEditor({ label, values, onChange, limit, empty, render, addLabel = 'Add item' }) {
  const change = (index, value) => onChange(values.map((item, i) => i === index ? value : item))
  return (
    <fieldset className="student-list">
      <legend>{label}</legend>
      {values.map((item, index) => (
        <div className="student-list-row" key={index}>
          {render(item, (value) => change(index, value), index)}
          <button type="button" className={addClass} aria-label={`Remove ${label.toLowerCase()} item ${index + 1}`}
            onClick={() => onChange(values.filter((_, i) => i !== index))}>Remove</button>
        </div>
      ))}
      <button type="button" className={addClass} disabled={values.length >= limit}
        onClick={() => onChange([...values, empty()])}>{addLabel}{addLabel === 'Add item' && <span className="sr-only"> to {label.toLowerCase()}</span>}</button>
    </fieldset>
  )
}

function Field({ field, values, options, update }) {
  const { name, label, type, max, limit, optional } = field
  const value = values[name]
  const set = (next) => update(name, next)
  if (type === 'choice') return <Choice label={label} value={value} choices={choicesFor(name, options, values)} onChange={set} />
  if (type === 'boolean') {
    return <label className="student-checkbox"><input type="checkbox" checked={value}
      onChange={(event) => set(event.target.checked)} /> {label}</label>
  }
  if (type === 'list') {
    return <ListEditor label={label} addLabel={field.addLabel} values={value} onChange={set} limit={limit} empty={() => ''}
      render={(item, change, index) => <Text label={`${field.itemLabel ?? 'Item'} ${index + 1}`} value={item} onChange={change} max={max} />} />
  }
  if (type === 'knowledge') {
    return <ListEditor label={label} values={value} onChange={set} limit={limit}
      empty={() => ({ name: '', proficiency: '' })} render={(item, change, index) => (
        <div className="student-grid">
          <Text label={`Name ${index + 1}`} value={item.name} max={max} onChange={(name) => change({ ...item, name })} />
          <Choice label="Proficiency" choices={options.proficiency} value={item.proficiency}
            onChange={(proficiency) => change({ ...item, proficiency })} />
        </div>
      )} />
  }
  if (type === 'projects') {
    if (!values.has_previous_projects) return null
    return <ListEditor label={label} values={value} onChange={set} limit={limit}
      empty={() => ({ title: '', description: '', technologies_used: [] })} render={(item, change, index) => (
        <>
          <Text label={`Project ${index + 1} title`} max={150} value={item.title} onChange={(title) => change({ ...item, title })} />
          <Text label="Description" max={2000} multiline value={item.description} onChange={(description) => change({ ...item, description })} />
          <ListEditor label="Technologies used" values={item.technologies_used ?? []} limit={30} empty={() => ''}
            onChange={(technologies_used) => change({ ...item, technologies_used })}
            render={(tech, setTech, number) => <Text label={`Technology ${number + 1}`} max={80} value={tech} onChange={setTech} />} />
        </>
      )} />
  }
  return <Text label={optional ? `${label} (optional)` : label} max={max} value={value} onChange={set} />
}

export function ProfileFields({ section, values, options, update, errors }) {
  const id = useId()
  return <div className="student-fields">
    {section.fields.map((field) => {
      const error = errorText(errors[field.name])
      return <div key={field.name} role="group" aria-label={field.label} aria-describedby={error ? `${id}-${field.name}` : undefined}>
        <Field field={field} values={values} options={options} update={update} />
        {error && <p id={`${id}-${field.name}`} className="student-error" role="alert">{error}</p>}
      </div>
    })}
  </div>
}

export function ProfileValues({ section, values, options }) {
  return <dl className="student-summary">
    {section.fields.map(({ name, label, type }) => {
      const value = values[name]
      let content = value || 'Not provided'
      if (type === 'choice') content = choicesFor(name, options, values).find((choice) => choice.value === value)?.label || content
      if (type === 'boolean') content = value ? 'Yes' : 'No'
      if (type === 'list' || type === 'knowledge' || type === 'projects') {
        content = value?.length ? <ul>{value.map((item, index) => <li key={index}>
          {type === 'list' ? item : type === 'knowledge'
            ? `${item.name} — ${choicesFor('proficiency', options, values).find((choice) => choice.value === item.proficiency)?.label ?? item.proficiency}`
            : <><strong>{item.title}</strong><div>{item.description}</div>{item.technologies_used?.length > 0 && <div>{item.technologies_used.join(', ')}</div>}</>}
        </li>)}</ul> : 'None provided'
      }
      return <div key={name}><dt>{label}</dt><dd>{content}</dd></div>
    })}
  </dl>
}
