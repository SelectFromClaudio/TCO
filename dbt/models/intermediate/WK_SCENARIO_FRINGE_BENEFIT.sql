{{ config(enabled=env_var('TCO_SCENARI_ATTIVI', 'false') == 'true') }}

-- Valore dell'auto secondo le regole, poi soglia di esenzione: il valore dell'auto si somma
-- agli altri fringe benefit e, se il totale supera la soglia, è imponibile per intero.
with caso as (
    select
        * exclude (DE_MOTIVO_SCARTO, FL_VALORE_ILLEGGIBILE, NR_RIGA)
        replace (coalesce(IM_ALTRO_FRINGE_BENEFIT_EUR, 0) as IM_ALTRO_FRINGE_BENEFIT_EUR),
        CD_SCENARIO as CD_CASO
    from {{ ref('WK_SCENARIO_CONTROLLO') }}
    where DE_MOTIVO_SCARTO is null
),

calcolo as (
    {{ regola_fringe_benefit('caso') }}
)

select
    c.CD_SCENARIO,
    c.NR_ANNO_IMPOSTA,
    c.CD_REGIME,
    c.PC_FRINGE_BENEFIT,
    c.IM_FRINGE_BENEFIT_EUR,
    s.IM_SOGLIA_EUR as IM_SOGLIA_FRINGE_BENEFIT_EUR,
    c.IM_ALTRO_FRINGE_BENEFIT_EUR,
    case
        when c.IM_ALTRO_FRINGE_BENEFIT_EUR > s.IM_SOGLIA_EUR
            then c.IM_ALTRO_FRINGE_BENEFIT_EUR
        when s.IM_SOGLIA_EUR is not null then 0
    end as IM_IMPONIBILE_SENZA_AUTO_EUR,
    case
        when c.IM_FRINGE_BENEFIT_EUR + c.IM_ALTRO_FRINGE_BENEFIT_EUR > s.IM_SOGLIA_EUR
            then c.IM_FRINGE_BENEFIT_EUR + c.IM_ALTRO_FRINGE_BENEFIT_EUR
        when c.IM_FRINGE_BENEFIT_EUR is not null and s.IM_SOGLIA_EUR is not null then 0
    end as IM_IMPONIBILE_CON_AUTO_EUR
from calcolo as c
left join {{ ref('RF_SOGLIA_FRINGE_BENEFIT') }} as s
    on
        c.FL_FIGLIO_CARICO = s.FL_FIGLIO_CARICO
        and {{ valida_nel_periodo('s', 'c.DT_RIFERIMENTO') }}
