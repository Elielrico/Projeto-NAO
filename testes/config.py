
ACOES = [
    "acenar",
    "beijos",
    "brincadeira_1",
    "brincadeira_2",
    "comemorar",
    "concordar",
    "conversar",
    "discordar",
    "duvida",
    "empatia",
    "nossa",
    "palmas",
    "pegaItem",
    "receberItem",
    "respiracao",
    "standard",
    "toca_aqui"
]

JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "new_preference": {
            "type": ["string", "null"]
        },
        "nao_action": {
            "type": ["string", "null"]
        },
        "speech": {
            "type": "string"
        }
    },
    "required": [
        "new_preference",
        "nao_action",
        "speech"
    ],
    "additionalProperties": False
}