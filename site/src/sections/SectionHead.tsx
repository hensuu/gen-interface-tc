type Props = {
  name: string
  zh?: string
  small?: boolean
}

export function SectionHead({ name, zh, small }: Props) {
  return (
    <header className="section-head">
      <div className="section-head__rules" aria-hidden="true">
        <hr className="section-head__rule section-head__rule--top" />
        <hr className="section-head__rule section-head__rule--bottom" />
      </div>
      <div className="section-head__title-row">
        <h2 className={`section-head__title${small ? ' section-head__title--small' : ''}`}>
          {name}
        </h2>
        {zh && (
          <h2 className={`section-head__title${small ? ' section-head__title--small' : ''}`}>
            {zh}
          </h2>
        )}
      </div>
    </header>
  )
}
