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
