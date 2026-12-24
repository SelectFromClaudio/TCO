{#
  Netto annuo in denaro di un lavoratore dipendente, prima di eventuali trattenute.

  Colonne richieste in `relazione`: CD_CASO, NR_ANNO_IMPOSTA, IM_RAL_EUR,
  IM_FRINGE_IMPONIBILE_EUR, PC_CONTRIBUTO_DIPENDENTE, FL_MASSIMALE.

  Nessuna soglia o aliquota è scritta qui: arrivano tutte dai seed RF_. Se manca una regola
  (anno non coperto, reddito sotto la prima fascia dei seed) IM_NETTO_EUR è null.
  Esclusi: addizionali, carichi di famiglia, trattamento integrativo.
#}
{% macro valida_nel_periodo(regola, data) -%}
{{ data }} between {{ regola }}.DT_VALIDITA_DA
            and coalesce({{ regola }}.DT_VALIDITA_A, date '9999-12-31')
{%- endmacro %}

{% macro nella_fascia(regola, reddito) -%}
{{ reddito }} > {{ regola }}.IM_REDDITO_OLTRE_EUR
            and ({{ regola }}.IM_REDDITO_FINO_EUR is null
                or {{ reddito }} <= {{ regola }}.IM_REDDITO_FINO_EUR)
{%- endmacro %}

{% macro rapporto_decrescente(regola, reddito) -%}
({{ regola }}.IM_REDDITO_FINO_EUR - {{ reddito }})
            / ({{ regola }}.IM_REDDITO_FINO_EUR - {{ regola }}.IM_REDDITO_OLTRE_EUR)
{%- endmacro %}

{% macro netto_dipendente(relazione) %}
with imponibile as (
    select
        c.*,
        make_date(c.NR_ANNO_IMPOSTA::integer, 12, 31) as DT_RIFERIMENTO,
        c.IM_RAL_EUR + c.IM_FRINGE_IMPONIBILE_EUR as IM_BASE_CONTRIBUTIVA_EUR
    from {{ relazione }} as c
),

contributi as (
    select
        i.*,
        case when i.FL_MASSIMALE then least(i.IM_BASE_CONTRIBUTIVA_EUR, s.IM_MASSIMALE_EUR)
            else i.IM_BASE_CONTRIBUTIVA_EUR end as IM_BASE_MASSIMALE_EUR,
        IM_BASE_MASSIMALE_EUR * i.PC_CONTRIBUTO_DIPENDENTE / 100
        + case when i.PC_CONTRIBUTO_DIPENDENTE < s.PC_ALIQUOTA_DIPENDENTE_LIMITE
            then greatest(IM_BASE_MASSIMALE_EUR - s.IM_PRIMA_FASCIA_EUR, 0)
                * s.PC_ALIQUOTA_AGGIUNTIVA / 100
            else 0
        end as IM_CONTRIBUTO_DIPENDENTE_EUR
    from imponibile as i
    inner join {{ ref('RF_SOGLIA_CONTRIBUTIVA') }} as s
        on {{ valida_nel_periodo('s', 'i.DT_RIFERIMENTO') }}
),

reddito as (
    select
        *,
        IM_BASE_CONTRIBUTIVA_EUR - IM_CONTRIBUTO_DIPENDENTE_EUR as IM_REDDITO_EUR
    from contributi
),

imposta as (
    select
        r.CD_CASO,
        sum(
            (least(r.IM_REDDITO_EUR, coalesce(s.IM_REDDITO_FINO_EUR, r.IM_REDDITO_EUR))
                - s.IM_REDDITO_OLTRE_EUR) * s.PC_IRPEF / 100
        ) as IM_IRPEF_LORDA_EUR
    from reddito as r
    inner join {{ ref('RF_SCAGLIONE_IRPEF') }} as s
        on
            {{ valida_nel_periodo('s', 'r.DT_RIFERIMENTO') }}
            and r.IM_REDDITO_EUR > s.IM_REDDITO_OLTRE_EUR
    group by r.CD_CASO
),

detrazione as (
    select
        r.CD_CASO,
        sum(
            d.IM_FISSO_EUR + coalesce(
                d.IM_VARIABILE_EUR
                -- round() evita che 0,3 rappresentato come 0,29999… perda una cifra
                * trunc(round(
                    {{ rapporto_decrescente('d', 'r.IM_REDDITO_EUR') }} * power(10, d.NR_DECIMALE_RAPPORTO), 6
                ))
                / power(10, d.NR_DECIMALE_RAPPORTO), 0
            )
        ) as IM_DETRAZIONE_LAVORO_EUR
    from reddito as r
    inner join {{ ref('RF_DETRAZIONE_LAVORO') }} as d
        on
            {{ valida_nel_periodo('d', 'r.DT_RIFERIMENTO') }}
            and {{ nella_fascia('d', 'r.IM_REDDITO_EUR') }}
    group by r.CD_CASO
    -- senza la fascia BASE il reddito è fuori dalle regole caricate
    having bool_or(d.CD_DETRAZIONE = 'BASE')
),

cuneo as (
    select
        r.CD_CASO,
        r.IM_REDDITO_EUR * c.PC_SOMMA / 100 as IM_SOMMA_CUNEO_EUR,
        c.IM_FISSO_EUR
        + coalesce(c.IM_VARIABILE_EUR * {{ rapporto_decrescente('c', 'r.IM_REDDITO_EUR') }}, 0)
            as IM_DETRAZIONE_CUNEO_EUR
    from reddito as r
    inner join {{ ref('RF_CUNEO_FISCALE') }} as c
        on
            {{ valida_nel_periodo('c', 'r.DT_RIFERIMENTO') }}
            and {{ nella_fascia('c', 'r.IM_REDDITO_EUR') }}
)

select
    r.*,
    i.IM_IRPEF_LORDA_EUR,
    d.IM_DETRAZIONE_LAVORO_EUR,
    c.IM_DETRAZIONE_CUNEO_EUR,
    c.IM_SOMMA_CUNEO_EUR,
    case when d.CD_CASO is not null and c.CD_CASO is not null then greatest(
        i.IM_IRPEF_LORDA_EUR - d.IM_DETRAZIONE_LAVORO_EUR - c.IM_DETRAZIONE_CUNEO_EUR, 0
    ) end as IM_IRPEF_NETTA_EUR,
    r.IM_RAL_EUR - r.IM_CONTRIBUTO_DIPENDENTE_EUR - IM_IRPEF_NETTA_EUR + c.IM_SOMMA_CUNEO_EUR
        as IM_NETTO_EUR
from reddito as r
left join imposta as i on r.CD_CASO = i.CD_CASO
left join detrazione as d on r.CD_CASO = d.CD_CASO
left join cuneo as c on r.CD_CASO = c.CD_CASO
{% endmacro %}
