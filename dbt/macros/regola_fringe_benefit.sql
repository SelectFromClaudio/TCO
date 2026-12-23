{#
  Applica le regole del fringe benefit a una relazione di casi.

  Colonne richieste in `relazione`: CD_CASO, NR_ANNO_IMPOSTA, CD_ALIMENTAZIONE
  (ELETTRICA | PLUGIN | ALTRA), NR_EMISSIONE_CO2_GKM, DT_ORDINE, DT_CONCESSIONE,
  DT_PRIMA_IMMATRICOLAZIONE, IM_COSTO_ACI_EUR_KM, IM_TRATTENUTA_EUR, FL_ACCESSORIO.

  Nessuna percentuale o data è scritta qui: arrivano tutte dai seed RF_.
  Se nessun regime è applicabile IM_FRINGE_BENEFIT_EUR è null (valore normale, fuori ambito).
#}
{% macro regola_fringe_benefit(relazione) %}
with regime as (
    select
        c.*,
        a.CD_REGIME,
        make_date(c.NR_ANNO_IMPOSTA::integer, 12, 31) as DT_RIFERIMENTO
    from {{ relazione }} as c
    left join {{ ref('RF_REGIME_FRINGE_BENEFIT') }} as a
        on
            make_date(c.NR_ANNO_IMPOSTA::integer, 12, 31)
            between a.DT_VALIDITA_DA and coalesce(a.DT_VALIDITA_A, date '9999-12-31')
            and c.DT_CONCESSIONE
            between a.DT_CONCESSIONE_DA and coalesce(a.DT_CONCESSIONE_A, date '9999-12-31')
            and (a.DT_ORDINE_A is null or c.DT_ORDINE <= a.DT_ORDINE_A)
    qualify row_number() over (partition by c.CD_CASO order by a.NR_PRIORITA) = 1
),

regola as (
    select
        g.*,
        r.PC_FRINGE_BENEFIT,
        r.DE_FONTE,
        g.IM_COSTO_ACI_EUR_KM * r.NR_PERCORRENZA_CONVENZIONALE_KM * r.PC_FRINGE_BENEFIT / 100
            as IM_VALORE_BASE_EUR,
        case
            when g.NR_ANNO_IMPOSTA > year(g.DT_PRIMA_IMMATRICOLAZIONE) + r.NR_ANZIANITA_MASSIMA
                then 1 + r.PC_MAGGIORAZIONE_ANZIANITA / 100
            else 1
        end as NR_FATTORE_ANZIANITA,
        case when g.FL_ACCESSORIO then 1 + r.PC_MAGGIORAZIONE_ACCESSORIO / 100 else 1 end
            as NR_FATTORE_ACCESSORIO
    from regime as g
    left join {{ ref('RF_REGOLA_FRINGE_BENEFIT') }} as r
        on
            g.CD_REGIME = r.CD_REGIME
            and g.DT_RIFERIMENTO
            between r.DT_VALIDITA_DA and coalesce(r.DT_VALIDITA_A, date '9999-12-31')
            and (r.CD_ALIMENTAZIONE = 'TUTTE' or r.CD_ALIMENTAZIONE = g.CD_ALIMENTAZIONE)
            and (r.NR_EMISSIONE_CO2_OLTRE_GKM is null
                or g.NR_EMISSIONE_CO2_GKM > r.NR_EMISSIONE_CO2_OLTRE_GKM)
            and (r.NR_EMISSIONE_CO2_FINO_GKM is null
                or g.NR_EMISSIONE_CO2_GKM <= r.NR_EMISSIONE_CO2_FINO_GKM)
)

select
    *,
    -- greatest() ignora i null: senza il case un caso fuori ambito varrebbe 0
    case when IM_VALORE_BASE_EUR is not null then round(
        greatest(
            IM_VALORE_BASE_EUR * NR_FATTORE_ANZIANITA * NR_FATTORE_ACCESSORIO
            - coalesce(IM_TRATTENUTA_EUR, 0), 0
        ), 2
    ) end as IM_FRINGE_BENEFIT_EUR
from regola
{% endmacro %}
