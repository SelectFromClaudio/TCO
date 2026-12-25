{% test intervallo(model, column_name, minimo, massimo) %}
select {{ column_name }}
from {{ model }}
where {{ column_name }} not between {{ minimo }} and {{ massimo }}
{% endtest %}

{% test combinazione_unica(model, colonne) %}
select {{ colonne | join(', ') }}
from {{ model }}
group by {{ colonne | join(', ') }}
having count(*) > 1
{% endtest %}

{#
  Periodi di validità dei seed RF_: DT_VALIDITA_A è inclusa e mai null (9999-12-31 = senza scadenza).
  Restituisce le righe con periodo mancante o invertito, e le coppie della stessa regola valide
  nello stesso giorno. I buchi tra due periodi sono ammessi: senza regola il calcolo dà null.

  chiave:   colonne che identificano la regola.
  da, a:    estremi della fascia (reddito, CO2, concessione). Null = nessun limite.
  da_incluso: true se anche l'estremo inferiore fa parte della fascia.
  tutte:    colonne della chiave in cui il valore TUTTE vale per ogni altro valore.
#}
{% test validita_rf(model, chiave=[], da=none, a=none, da_incluso=false, tutte=[]) %}
with riga as (
    select
        *,
        row_number() over () as NR_RIGA
    from {{ model }}
)

select
    x.NR_RIGA,
    null as NR_RIGA_SOVRAPPOSTA
from riga as x
where
    x.DT_VALIDITA_DA is null
    or x.DT_VALIDITA_A is null
    or x.DT_VALIDITA_A < x.DT_VALIDITA_DA
union all
select
    x.NR_RIGA,
    y.NR_RIGA as NR_RIGA_SOVRAPPOSTA
from riga as x
inner join riga as y
    on
        x.NR_RIGA < y.NR_RIGA
        and x.DT_VALIDITA_DA <= y.DT_VALIDITA_A
        and y.DT_VALIDITA_DA <= x.DT_VALIDITA_A
        {% for colonna in chiave %}
        and (
            x.{{ colonna }} = y.{{ colonna }}
            {% if colonna in tutte %}or 'TUTTE' in (x.{{ colonna }}, y.{{ colonna }}){% endif %}
        )
        {% endfor %}
        {% if da %}
        {% set confronto = '<=' if da_incluso else '<' %}
        and (x.{{ da }} is null or y.{{ a }} is null or x.{{ da }} {{ confronto }} y.{{ a }})
        and (y.{{ da }} is null or x.{{ a }} is null or y.{{ da }} {{ confronto }} x.{{ a }})
        {% endif %}
{% endtest %}

{#
  Fasce dimenticate nei seed RF_, controllate a ogni inizio o cambio di validità. Restituisce:
  GRUPPO_ASSENTE   un gruppo di `sempre_presenti` manca mentre altre righe sono valide;
  BUCO             due fasce consecutive non si toccano;
  INIZIO_MANCANTE  la prima fascia non parte da zero (solo con da_zero);
  FINE_MANCANTE    l'ultima fascia ha un limite, e il gruppo non è tra le `limitate`.
  Un periodo senza nessuna riga valida è ammesso.

  chiave:     colonne che identificano il gruppo di fasce; nelle liste i valori si uniscono con |.
  da_incluso: true se la fascia parte il giorno dopo la fine della precedente (date).
#}
{% test fasce_complete(
    model, da, a, chiave=[], sempre_presenti=[], limitate=[], da_zero=false, da_incluso=false
) %}
with riga as (
    select
        concat_ws('|', '' {%- for colonna in chiave %}, {{ colonna }}{% endfor %})[2:] as CD_GRUPPO,
        {{ da }} as DA,
        {{ a }} as A,
        DT_VALIDITA_DA,
        DT_VALIDITA_A
    from {{ model }}
),

giorno as (
    select DT_VALIDITA_DA as DT_CONTROLLO from riga
    union
    select DT_VALIDITA_A + 1 from riga where DT_VALIDITA_A < date '9999-12-31'
),

valida as (
    select
        g.DT_CONTROLLO,
        r.*,
        lag(r.A) over fascia as A_PRECEDENTE,
        row_number() over fascia = 1 as FL_PRIMA,
        lead(r.CD_GRUPPO) over fascia is null as FL_ULTIMA
    from giorno as g
    inner join riga as r on g.DT_CONTROLLO between r.DT_VALIDITA_DA and r.DT_VALIDITA_A
    window fascia as (partition by g.DT_CONTROLLO, r.CD_GRUPPO order by r.DA nulls first)
)

select DT_CONTROLLO, CD_GRUPPO, 'BUCO' as DE_PROBLEMA
from valida
where DA > A_PRECEDENTE{{ ' + 1' if da_incluso }}
union all
select DT_CONTROLLO, CD_GRUPPO, 'FINE_MANCANTE'
from valida
where FL_ULTIMA and A is not null
    {% if limitate %}and CD_GRUPPO not in ('{{ limitate | join("', '") }}'){% endif %}
{% if da_zero %}
union all
select DT_CONTROLLO, CD_GRUPPO, 'INIZIO_MANCANTE'
from valida
where FL_PRIMA and DA > 0
{% endif %}
{% for gruppo in sempre_presenti %}
union all
select DT_CONTROLLO, '{{ gruppo }}', 'GRUPPO_ASSENTE'
from valida
group by DT_CONTROLLO
having not bool_or(CD_GRUPPO = '{{ gruppo }}')
{% endfor %}
{% endtest %}
