# -*- coding: utf-8 -*-
"""
Arquivo relativo a funcionalidade ARQUIVADA de emitir RPS (Recibo Provisório de Serviços) e gerar NFSe (Nota Fiscal de Serviços Eletrônica) para o serviço GerarNfse do Nota Carioca (Rio de Janeiro). A decisão de arquivamento se deve ao fato de que o processo de emitir a nota fiscal não era a real dor do cliente e necessitava de um esforço de desenvolvimento que não se justificava frente ao valor que ela geraria. A funcionalidade foi arquivada, mas o código permanece no repositório para referência futura.
"""
"""
Monta e assina o XML de um RPS para o serviço GerarNfse do Nota Carioca (Rio de Janeiro).

Baseado em:
- Manual de Integração ABRASF (padrão nacional)
- schemas/nfse_pcrj_v01.xsd e schemas/tipos_nfse_v01.xsd (schemas reais do Rio)
- exemplos/GerarNfseEnvio.xml (exemplo real fornecido pela prefeitura)
"""
"""
Uso típico:
    from rps_builder import montar_rps_dict, montar_gerar_nfse_envio, assinar_infrps

    dados = {
        "numero_rps": "1",
        "serie_rps": "ABC",
        ... (ver montar_rps_dict para todos os campos)
    }
    envio_sem_assinar = montar_gerar_nfse_envio(dados)
    xml_assinado = assinar_infrps(envio_sem_assinar, pfx_path="certificado.pfx", pfx_senha="1234")
"""
from lxml import etree
from signxml import XMLSigner, methods
from signxml.algorithms import CanonicalizationMethod, SignatureMethod, DigestAlgorithm
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.hazmat.primitives.serialization import Encoding

NS_ABRASF = "http://www.abrasf.org.br/ABRASF/arquivos/nfse.xsd"
NS_RIO = "http://notacarioca.rio.gov.br/WSNacional/XSD/1/nfse_pcrj_v01.xsd"
NS_DSIG = "http://www.w3.org/2000/09/xmldsig#"


def _el(tag, ns, text=None, **attribs):
    """Cria um elemento lxml no namespace informado, com texto e atributos opcionais."""
    e = etree.Element(f"{{{ns}}}{tag}", nsmap={None: ns} if ns else None)
    if text is not None:
        e.text = str(text)
    for k, v in attribs.items():
        e.set(k, str(v))
    return e


def _sub(parent, tag, ns, text=None, **attribs):
    e = etree.SubElement(parent, f"{{{ns}}}{tag}")
    if text is not None:
        e.text = str(text)
    for k, v in attribs.items():
        e.set(k, str(v))
    return e


def montar_rps_dict(
    *,
    numero_rps,
    serie_rps,
    tipo_rps,  # "1"=RPS, "2"=Nota Fiscal Conjugada, "3"=Cupom
    data_emissao,  # datetime, formato AAAA-MM-DDTHH:mm:ss
    natureza_operacao,  # "1" a "6", ver tabela do manual
    optante_simples_nacional,  # "1"=Sim, "2"=Não
    incentivador_cultural,  # "1"=Sim, "2"=Não
    status_rps,  # "1"=Normal, "2"=Cancelado
    valor_servicos,
    item_lista_servico,
    codigo_tributacao_municipio,
    discriminacao,
    codigo_municipio,  # código IBGE, ex: 3304557 = Rio de Janeiro
    cnpj_prestador,
    inscricao_municipal_prestador,
    tomador_cnpj=None,
    tomador_cpf=None,
    tomador_razao_social=None,
    tomador_endereco=None,  # dict opcional: endereco, numero, complemento, bairro, codigo_municipio, uf, cep
    valor_deducoes=0,
    valor_pis=0,
    valor_cofins=0,
    valor_inss=0,
    valor_ir=0,
    valor_csll=0,
    iss_retido="2",  # "1"=Sim, "2"=Não
    valor_iss=0,
    outras_retencoes=0,
    aliquota=None,
    desconto_incondicionado=0,
    desconto_condicionado=0,
):
    """Empacota os dados de um RPS num dict simples, já com defaults sensatos.
    Retorna o dict pronto pra passar pra montar_gerar_nfse_envio()."""
    return locals()


def _build_inf_rps(dados: dict, rps_id: str = "R1"):
    inf_rps = _el("InfRps", NS_ABRASF, Id=rps_id)

    ident = _sub(inf_rps, "IdentificacaoRps", NS_ABRASF)
    _sub(ident, "Numero", NS_ABRASF, dados["numero_rps"])
    _sub(ident, "Serie", NS_ABRASF, dados["serie_rps"])
    _sub(ident, "Tipo", NS_ABRASF, dados["tipo_rps"])

    _sub(inf_rps, "DataEmissao", NS_ABRASF, dados["data_emissao"])
    _sub(inf_rps, "NaturezaOperacao", NS_ABRASF, dados["natureza_operacao"])
    _sub(inf_rps, "OptanteSimplesNacional", NS_ABRASF, dados["optante_simples_nacional"])
    _sub(inf_rps, "IncentivadorCultural", NS_ABRASF, dados["incentivador_cultural"])
    _sub(inf_rps, "Status", NS_ABRASF, dados["status_rps"])

    servico = _sub(inf_rps, "Servico", NS_ABRASF)
    valores = _sub(servico, "Valores", NS_ABRASF)
    _sub(valores, "ValorServicos", NS_ABRASF, _fmt_valor(dados["valor_servicos"]))
    if dados.get("valor_deducoes"):
        _sub(valores, "ValorDeducoes", NS_ABRASF, _fmt_valor(dados["valor_deducoes"]))
    if dados.get("valor_pis"):
        _sub(valores, "ValorPis", NS_ABRASF, _fmt_valor(dados["valor_pis"]))
    if dados.get("valor_cofins"):
        _sub(valores, "ValorCofins", NS_ABRASF, _fmt_valor(dados["valor_cofins"]))
    if dados.get("valor_inss"):
        _sub(valores, "ValorInss", NS_ABRASF, _fmt_valor(dados["valor_inss"]))
    if dados.get("valor_ir"):
        _sub(valores, "ValorIr", NS_ABRASF, _fmt_valor(dados["valor_ir"]))
    if dados.get("valor_csll"):
        _sub(valores, "ValorCsll", NS_ABRASF, _fmt_valor(dados["valor_csll"]))
    _sub(valores, "IssRetido", NS_ABRASF, dados["iss_retido"])
    if dados.get("valor_iss"):
        _sub(valores, "ValorIss", NS_ABRASF, _fmt_valor(dados["valor_iss"]))
    if dados.get("outras_retencoes"):
        _sub(valores, "OutrasRetencoes", NS_ABRASF, _fmt_valor(dados["outras_retencoes"]))
    if dados.get("aliquota") is not None:
        _sub(valores, "Aliquota", NS_ABRASF, _fmt_aliquota(dados["aliquota"]))
    if dados.get("desconto_incondicionado"):
        _sub(valores, "DescontoIncondicionado", NS_ABRASF, _fmt_valor(dados["desconto_incondicionado"]))
    if dados.get("desconto_condicionado"):
        _sub(valores, "DescontoCondicionado", NS_ABRASF, _fmt_valor(dados["desconto_condicionado"]))

    _sub(servico, "ItemListaServico", NS_ABRASF, dados["item_lista_servico"])
    _sub(servico, "CodigoTributacaoMunicipio", NS_ABRASF, dados["codigo_tributacao_municipio"])
    _sub(servico, "Discriminacao", NS_ABRASF, dados["discriminacao"])
    _sub(servico, "CodigoMunicipio", NS_ABRASF, dados["codigo_municipio"])

    prestador = _sub(inf_rps, "Prestador", NS_ABRASF)
    _sub(prestador, "Cnpj", NS_ABRASF, dados["cnpj_prestador"])
    _sub(prestador, "InscricaoMunicipal", NS_ABRASF, dados["inscricao_municipal_prestador"])

    tomador = _sub(inf_rps, "Tomador", NS_ABRASF)
    ident_tomador = _sub(tomador, "IdentificacaoTomador", NS_ABRASF)
    cpf_cnpj = _sub(ident_tomador, "CpfCnpj", NS_ABRASF)
    if dados.get("tomador_cnpj"):
        _sub(cpf_cnpj, "Cnpj", NS_ABRASF, dados["tomador_cnpj"])
    elif dados.get("tomador_cpf"):
        _sub(cpf_cnpj, "Cpf", NS_ABRASF, dados["tomador_cpf"])
    else:
        raise ValueError("Informe tomador_cnpj ou tomador_cpf")

    if dados.get("tomador_razao_social"):
        _sub(tomador, "RazaoSocial", NS_ABRASF, dados["tomador_razao_social"])

    if dados.get("tomador_endereco"):
        end = dados["tomador_endereco"]
        endereco_el = _sub(tomador, "Endereco", NS_ABRASF)
        if end.get("endereco"):
            _sub(endereco_el, "Endereco", NS_ABRASF, end["endereco"])
        if end.get("numero"):
            _sub(endereco_el, "Numero", NS_ABRASF, end["numero"])
        if end.get("complemento"):
            _sub(endereco_el, "Complemento", NS_ABRASF, end["complemento"])
        if end.get("bairro"):
            _sub(endereco_el, "Bairro", NS_ABRASF, end["bairro"])
        if end.get("codigo_municipio"):
            _sub(endereco_el, "CodigoMunicipio", NS_ABRASF, end["codigo_municipio"])
        if end.get("uf"):
            _sub(endereco_el, "Uf", NS_ABRASF, end["uf"])
        if end.get("cep"):
            _sub(endereco_el, "Cep", NS_ABRASF, end["cep"])

    return inf_rps


def _fmt_valor(v):
    """Formata valor monetário: ponto decimal, sem separador de milhar (regra do manual, seção 3.2)."""
    return f"{float(v):.2f}"


def _fmt_aliquota(v):
    """Formata alíquota como fração decimal (ex: 5% -> 0.05), regra do manual seção 3.2."""
    return f"{float(v):.4f}".rstrip("0").rstrip(".") or "0"


def montar_gerar_nfse_envio(dados: dict, rps_id: str = "R1"):
    """Monta o XML completo (sem assinatura) do GerarNfseEnvio."""
    envio = _el("GerarNfseEnvio", NS_RIO)
    rps = _sub(envio, "Rps", NS_RIO)
    inf_rps = _build_inf_rps(dados, rps_id=rps_id)
    rps.append(inf_rps)
    return envio


def _carregar_certificado(pfx_path: str, pfx_senha: str):
    with open(pfx_path, "rb") as f:
        pfx_data = f.read()
    private_key, cert, _extra_certs = pkcs12.load_key_and_certificates(
        pfx_data, pfx_senha.encode("utf-8")
    )
    return private_key, cert


class _XMLSignerAbrasf(XMLSigner):
    """O padrão ABRASF (2008), ainda em uso pelo Nota Carioca, exige SHA-1/RSA-SHA1.
    O signxml bloqueia SHA-1 por padrão (com razão, é um algoritmo legado), mas aqui
    não temos escolha: é o que o webservice da prefeitura exige e valida. Por isso
    pulamos apenas essa checagem específica do signxml, mantendo todo o resto do
    fluxo de assinatura real e íntegro."""

    def check_deprecated_methods(self):
        pass


def assinar_infrps(envio_element, pfx_path: str, pfx_senha: str, rps_id: str = "R1"):
    """Assina digitalmente o InfRps dentro do GerarNfseEnvio, usando o certificado A1 (.pfx).

    Segue o padrão exigido pelo manual (seção 3.2.4): SHA-1 / RSA-SHA1 / C14N 1.0.
    Retorna o elemento GerarNfseEnvio completo, com a assinatura já embutida no Rps.
    """
    private_key, cert = _carregar_certificado(pfx_path, pfx_senha)
    cert_pem = cert.public_bytes(Encoding.PEM)

    inf_rps = envio_element.find(f".//{{{NS_ABRASF}}}InfRps")
    if inf_rps is None:
        raise ValueError("InfRps não encontrado no elemento fornecido")
    rps = inf_rps.getparent()  # <Rps>, filho de <GerarNfseEnvio>

    signer = _XMLSignerAbrasf(
        method=methods.enveloped,
        signature_algorithm=SignatureMethod.RSA_SHA1,
        digest_algorithm=DigestAlgorithm.SHA1,
        c14n_algorithm=CanonicalizationMethod.CANONICAL_XML_1_0,
    )
    # Assinamos o elemento <Rps> (não o <InfRps>): o schema real exige que a
    # <Signature> fique como IRMÃ do <InfRps> dentro de <Rps>, não aninhada
    # dentro do próprio InfRps. A referência via URI="#R1" aponta pro Id do
    # InfRps mesmo com a Signature ficando um nível acima.
    signed_rps = signer.sign(
        rps,
        key=private_key,
        cert=cert_pem,
        reference_uri=f"#{rps_id}",
    )

    # signxml.sign() retorna um elemento NOVO (não modifica in-place), então
    # precisamos substituir o <Rps> original pela versão assinada na árvore.
    parent = rps.getparent()
    parent.replace(rps, signed_rps)
    return envio_element


def para_string(elemento) -> str:
    """Serializa pra string XML (UTF-8), sem indentação extra -- como o manual pede
    (seção 3.2: não incluir espaços/quebras de linha desnecessárias)."""
    return etree.tostring(elemento, xml_declaration=True, encoding="UTF-8").decode("utf-8")
