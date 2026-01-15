"""
Implement Config Library:
Config is a JSON file
Library Provides ability to
Initialise with config files (Read Only)
Get a config value

Eg:
{
	"featureA": {
		"enabled_users": [
			"hrishi@enterpret.com"
		]
	},
	"scoreThreshold": 60
}

Get list of enabled users -> ["hrishi@enterpret.com" ]
get "featureA.enabled_users" : []
"featureA": {}

Requirements:
1. user adds a config (Config Manager)
2. user search for a key in side the config.

"""
from cosell.enterpret.config_manager import create_config_manager

product_a_config = create_config_manager()
product_a_config.add_config(config={
	"featureA": {
		"enabled_users": [
			"hrishi@enterpret.com"
		]
	},
	"scoreThreshold": 60
 }
)


product_b_config = create_config_manager()
product_b_config.add_config(config={
	"featureB": {
		"enabled_users": [
			"hrishi@enterpret.com"
		]
	},
	"scoreThreshold": 60
})


