// Bounded numerical kernels for Arandu Native. JSON input/output.
#pragma once
#include <algorithm>
#include <future>
#include <numeric>
namespace arandu_ai {
using Vec=std::vector<double>;
using Mat=std::vector<Vec>;
inline double finite(double x){if(!std::isfinite(x))fail("resultado nao finito");return x;}
inline Vec vector(const V& v,size_t max=4096){
    const auto& a=v.as_array();if(a.empty()||a.size()>max)fail("tamanho de vetor invalido");
    Vec out;for(const auto& x:a){if(!num(x))fail("numero esperado");double n=static_cast<double>(number(x));if(!std::isfinite(n)||std::abs(n)>1e12)fail("numero fora dos limites");out.push_back(n);}return out;
}
inline Mat matrix(const V& v){
    const auto& a=v.as_array();if(a.empty()||a.size()>128)fail("dimensao invalida");
    Mat m;for(const auto& x:a){auto row=vector(x,128);if(!m.empty()&&row.size()!=m[0].size())fail("matriz irregular");m.push_back(std::move(row));}return m;
}
inline double mean(const Vec& x){return finite(std::accumulate(x.begin(),x.end(),0.0)/x.size());}
inline double dot(const Vec& a,const Vec& b){if(a.size()!=b.size())fail("dimensoes diferentes");return finite(std::inner_product(a.begin(),a.end(),b.begin(),0.0));}
inline j::array json_vec(const Vec& v){j::array a;for(double x:v)a.emplace_back(finite(x));return a;}
inline Mat multiply(const Mat& a,const Mat& b,unsigned workers){
    if(a[0].size()!=b.size())fail("dimensoes incompativeis");
    Mat out(a.size(),Vec(b[0].size()));
    workers=std::min<unsigned>(std::max(1u,workers),static_cast<unsigned>(a.size()));
    std::vector<std::future<void>> jobs;
    for(unsigned t=0;t<workers;++t)jobs.push_back(std::async(std::launch::async,[&,t]{
        for(size_t i=t;i<a.size();i+=workers)for(size_t k=0;k<b.size();++k)for(size_t q=0;q<b[0].size();++q)out[i][q]+=a[i][k]*b[k][q];
    }));
    for(auto& job:jobs)job.get();
    return out;
}
} // namespace arandu_ai
#include "mlp.hpp"
namespace arandu_ai {
inline V execute(const j::object& req){
    auto op=str(req.at("op"));
    if(op=="train_mlp")return train_mlp(req);
    if(op=="predict_mlp")return predict_mlp(req);
    if(op=="mean"||op=="stats"){
        auto x=vector(req.at("x"));double avg=mean(x),sum=0;
        for(double v:x)sum+=(v-avg)*(v-avg);
        if(op=="mean")return V(avg);
        return j::object{{"mean",avg},{"variance",finite(sum/x.size())},{"min",*std::min_element(x.begin(),x.end())},{"max",*std::max_element(x.begin(),x.end())}};
    }
    if(op=="dot")return V(dot(vector(req.at("a")),vector(req.at("b"))));
    if(op=="matmul"){
        unsigned workers=2;if(auto p=req.if_contains("workers")){auto n=p->as_int64();if(n<1||n>4)fail("workers deve ser 1 a 4");workers=static_cast<unsigned>(n);}
        auto m=multiply(matrix(req.at("a")),matrix(req.at("b")),workers);
        j::array out;for(const auto& row:m)out.emplace_back(json_vec(row));return out;
    }
    if(op=="linear_regression"){
        auto x=vector(req.at("x")),y=vector(req.at("y"));if(x.size()!=y.size()||x.size()<2)fail("amostras invalidas");
        double mx=mean(x),my=mean(y),cov=0,var=0;
        for(size_t i=0;i<x.size();++i){cov+=(x[i]-mx)*(y[i]-my);var+=(x[i]-mx)*(x[i]-mx);}
        if(var==0)fail("variancia zero");
        double slope=finite(cov/var),intercept=finite(my-slope*mx),sse=0;
        for(size_t i=0;i<x.size();++i){double error=y[i]-(slope*x[i]+intercept);sse+=error*error;}
        j::object out{{"slope",slope},{"intercept",intercept},{"mse",finite(sse/x.size())}};
        if(auto p=req.if_contains("predict")){Vec vals;for(double v:vector(*p))vals.push_back(finite(slope*v+intercept));out["predictions"]=json_vec(vals);}
        return out;
    }
    if(op=="neuron"){
        auto x=vector(req.at("x")),w=vector(req.at("weights"));double z=dot(x,w);
        if(auto p=req.if_contains("bias")){if(!num(*p))fail("bias numerico esperado");z=finite(z+static_cast<double>(number(*p)));}
        double prediction=z>=0?1/(1+std::exp(-z)):std::exp(z)/(1+std::exp(z));
        return j::object{{"activation",prediction}};
    }
    fail("operacao desconhecida");
}
} // namespace arandu_ai
