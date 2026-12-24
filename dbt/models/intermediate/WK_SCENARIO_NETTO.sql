{{ config(enabled=env_var('TCO_SCENARI_ATTIVI', 'false') == 'true') }}

-- Due righe per scenario: lo stesso dipendente con e senza l'auto.
with ipotesi as (
    select
        f.CD_SCENARIO,
        f.NR_ANNO_IMPOSTA,
        a.FL_AUTO,
        concat_ws('|', f.CD_SCENARIO, a.FL_AUTO) as CD_CASO,
        s.IM_RAL_EUR,
        case when a.FL_AUTO then f.IM_IMPONIBILE_CON_AUTO_EUR else f.IM_IMPONIBILE_SENZA_AUTO_EUR end
            as IM_FRINGE_IMPONIBILE_EUR,
        s.PC_CONTRIBUTO_DIPENDENTE,
        s.PC_CONTRIBUTO_DATORE_MASSIMALE,
        s.PC_CONTRIBUTO_DATORE_ALTRO,
        s.FL_MASSIMALE
    from {{ ref('WK_SCENARIO_FRINGE_BENEFIT') }} as f
    inner join {{ ref('WK_SCENARIO_CONTROLLO') }} as s
        on f.CD_SCENARIO = s.CD_SCENARIO and s.DE_MOTIVO_SCARTO is null
    cross join (values (true), (false)) as a (FL_AUTO) -- noqa: AL05
),

calcolo as (
    {{ netto_dipendente('ipotesi') }}
)

select
    i.CD_SCENARIO,
    i.NR_ANNO_IMPOSTA,
    i.FL_AUTO,
    i.IM_RAL_EUR,
    i.IM_FRINGE_IMPONIBILE_EUR,
    c.IM_CONTRIBUTO_DIPENDENTE_EUR,
    c.IM_BASE_MASSIMALE_EUR * i.PC_CONTRIBUTO_DATORE_MASSIMALE / 100
    + c.IM_BASE_CONTRIBUTIVA_EUR * i.PC_CONTRIBUTO_DATORE_ALTRO / 100 as IM_CONTRIBUTO_DATORE_EUR,
    c.IM_REDDITO_EUR,
    c.IM_IRPEF_LORDA_EUR,
    c.IM_DETRAZIONE_LAVORO_EUR,
    c.IM_DETRAZIONE_CUNEO_EUR,
    c.IM_SOMMA_CUNEO_EUR,
    c.IM_IRPEF_NETTA_EUR,
    c.IM_NETTO_EUR
from ipotesi as i
left join calcolo as c on i.CD_CASO = c.CD_CASO
