# Predict only from an explicitly labeled axis and an unlabeled U2 spectral table.
args <- commandArgs(trailingOnly=TRUE)
if(length(args)!=6L) stop("Usage: predict.R model.rds spectra.csv axis.csv output.csv axis_unit signal_unit")
script <- sub("^--file=","",grep("^--file=",commandArgs(FALSE),value=TRUE)[1L])
engine <- dirname(normalizePath(script))
source(file.path(engine,"learners.R"),encoding="UTF-8")
source(file.path(engine,"spectra.R"),encoding="UTF-8")
if(file.exists(args[4L])) stop("Prediction destination already exists.")
b <- u3_load_bundle(args[1L])
grid <- u3_read_axis(args[3L]); X <- u3_read_spectra(args[2L],grid$feature_names)
values <- u3_predict_bundle(b,X,grid$axis,args[5L],args[6L])
tmp <- tempfile(pattern=".pred-",tmpdir=dirname(args[4L]))
tryCatch({
  lines <- data.frame(spectrum_id=rownames(X),prediction=sprintf("%.17g",values))
  utils::write.csv(lines,tmp,row.names=FALSE,fileEncoding="UTF-8")
  if(file.exists(args[4L]) || !file.rename(tmp,args[4L])) stop("Failed to publish predictions.")
},finally=unlink(tmp))

