# Referencia externa del análisis multigrupo: cSEM (MICOM y diferencias entre grupos en PLS-SEM) y
# lavaan (invarianza de medida configural, métrica, escalar y estricta en el SEM por covarianzas).
# Escribe en formato largo (bloque, tipo, a, b, valor).
#   Rscript validar_multigrupo.R <encuesta_demo.csv> <salida.csv>
args <- commandArgs(trailingOnly = TRUE)
d <- read.csv(args[1])
filas <- list()
poner <- function(bloque, tipo, a, b, valor) {
  filas[[length(filas) + 1]] <<- data.frame(bloque = bloque, tipo = tipo, a = a, b = b, valor = as.numeric(valor))
}

# ---------------------------------------------------------------- lavaan: invarianza de medida por sexo y por área
suppressPackageStartupMessages(library(lavaan))
medicion <- "
  clima =~ cli1 + cli2 + cli3
  compromiso =~ com1 + com2 + com3
  desempeno =~ des1 + des2 + des3
"
niveles <- list(configural = "", metrica = "loadings", escalar = c("loadings", "intercepts"),
                estricta = c("loadings", "intercepts", "residuals"))
for (grupo in c("sexo", "area")) {
  for (n in names(niveles)) {
    f <- cfa(medicion, data = d, group = grupo, group.equal = niveles[[n]])
    m <- fitMeasures(f, c("chisq", "df", "pvalue", "cfi", "tli", "rmsea", "srmr", "aic", "bic", "npar"))
    for (k in names(m)) poner(paste0("lavaan_", grupo), n, k, "", m[[k]])
  }
}

# ---------------------------------------------------------------- cSEM: PLS por grupos, MICOM y permutación
suppressPackageStartupMessages(library(cSEM))
modelo <- "
  clima <~ cli1 + cli2 + cli3
  compromiso <~ com1 + com2 + com3
  desempeno <~ des1 + des2 + des3
  compromiso ~ clima
  desempeno ~ clima + compromiso
"
cols <- c("cli1", "cli2", "cli3", "com1", "com2", "com3", "des1", "des2", "des3", "sexo")
res <- csem(.data = d[, cols], .model = modelo, .id = "sexo", .PLS_modes = "modeA", .PLS_weight_scheme_inner = "path")
for (g in names(res)) {
  p <- res[[g]]$Estimates$Path_estimates
  for (i in rownames(p)) for (j in colnames(p)) if (p[i, j] != 0) poner("csem_rutas", g, j, i, p[i, j])
  w <- res[[g]]$Estimates$Weight_estimates
  for (i in rownames(w)) for (j in colnames(w)) if (w[i, j] != 0) poner("csem_pesos", g, j, i, w[i, j])
}
mi <- testMICOM(res, .R = 2000, .seed = 7, .verbose = FALSE)
str(mi, max.level = 3)
s2 <- mi$Step2
for (k in names(s2$Test_statistic[[1]])) poner("micom_c", "c", k, "", s2$Test_statistic[[1]][[k]])
cv <- s2$Critical_value[[1]]
for (k in colnames(cv)) poner("micom_c", "cuantil5", k, "", cv["5%", k])
s3 <- mi$Step3
for (que in c("Mean", "Var")) {
  ts <- s3[[que]]$Test_statistic[[1]]
  for (k in names(ts)) poner("micom_3", paste0(que, "_dif"), k, "", ts[[k]])
  cv <- s3[[que]]$Critical_value[[1]]
  for (k in colnames(cv)) { poner("micom_3", paste0(que, "_inf"), k, "", cv[1, k]); poner("micom_3", paste0(que, "_sup"), k, "", cv[nrow(cv), k]) }
}
mg <- testMGD(res, .approach_mgd = "Chin", .R_permutation = 2000, .seed = 7, .verbose = FALSE, .parameters_to_compare = "
  compromiso ~ clima
  desempeno ~ clima + compromiso")
str(mg$Chin, max.level = 3)

write.csv(do.call(rbind, filas), args[2], row.names = FALSE)
cat("listo:", length(filas), "valores\n")
