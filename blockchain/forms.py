from django import forms


class BlockchainDeployForm(forms.Form):
    provider_uri = forms.URLField(
        label="Provider URI",
        initial="http://127.0.0.1:7545",
        widget=forms.URLInput(attrs={"placeholder": "http://127.0.0.1:7545"}),
    )
    deployer_address = forms.CharField(
        label="Wallet address",
        widget=forms.TextInput(attrs={"placeholder": "0x..."}),
    )
    private_key = forms.CharField(
        label="Private key",
        widget=forms.PasswordInput(
            attrs={"placeholder": "Paste private key for one-time deployment"}
        ),
        strip=True,
    )
    persist_config = forms.BooleanField(
        label="Save provider and contract address to .env",
        required=False,
        initial=True,
    )
