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
