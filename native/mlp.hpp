// One-hidden-layer MLP with deterministic initialization and full-batch backpropagation.
#pragma once
#include <random>
namespace arandu_ai {
inline double sigmoid(double z){z=finite(z);return z>=0?1/(1+std::exp(-z)):std::exp(z)/(1+std::exp(z));}
inline double bounded_number(const V& v,double lo,double hi){
    if(!num(v))fail("numero esperado");
    double n=static_cast<double>(number(v));if(!std::isfinite(n)||n<lo||n>hi)fail("numero fora dos limites");return n;
}
inline j::object train_mlp(const j::object& req){
    auto x=matrix(req.at("x"));auto y=vector(req.at("y"),128);
    if(x.size()!=y.size()||x[0].size()>16)fail("dimensoes invalidas");
    for(double v:y)if(v!=0&&v!=1)fail("classes devem ser 0 ou 1");
    for(const auto& row:x)for(double v:row)if(std::abs(v)>10)fail("normalize as entradas para [-10,10]");
    I hidden=4,epochs=5000;
    double lr=1.0;
    if(auto p=req.if_contains("hidden"))hidden=p->as_int64();
    if(auto p=req.if_contains("epochs"))epochs=p->as_int64();
    if(auto p=req.if_contains("lr"))lr=bounded_number(*p,0.001,2);
    if(hidden<1||hidden>16||epochs<1||epochs>10000||epochs*hidden*static_cast<I>(x.size())*static_cast<I>(x[0].size())>20000000)fail("limite de treinamento");
    size_t h=static_cast<size_t>(hidden),d=x[0].size();
    std::mt19937 rng(42);std::uniform_real_distribution<double> init(-1,1);
    Mat w(h,Vec(d));Vec b(h),v(h);double bias=0;
    for(auto& row:w)for(double& a:row)a=init(rng);
    for(size_t i=0;i<h;++i){b[i]=init(rng);v[i]=init(rng);}
    auto forward=[&](const Vec& row){
        Vec a(h);for(size_t i=0;i<h;++i)a[i]=sigmoid(dot(w[i],row)+b[i]);
        return std::make_pair(a,sigmoid(dot(v,a)+bias));
    };
    auto loss=[&](){
        double total=0;for(size_t r=0;r<x.size();++r){
            double p=std::clamp(forward(x[r]).second,1e-12,1-1e-12);
            total-=y[r]*std::log(p)+(1-y[r])*std::log1p(-p);
        }return total/x.size();
    };
    double initial=loss();
    for(I epoch=0;epoch<epochs;++epoch){
        Mat dw(h,Vec(d));Vec db(h),dv(h);double dc=0;
        for(size_t r=0;r<x.size();++r){
            auto f=forward(x[r]);double err=f.second-y[r];dc+=err;
            for(size_t i=0;i<h;++i){
                dv[i]+=err*f.first[i];double delta=err*v[i]*f.first[i]*(1-f.first[i]);
                db[i]+=delta;for(size_t k=0;k<d;++k)dw[i][k]+=delta*x[r][k];
            }
        }
        double step=lr/x.size();bias=finite(bias-step*dc);
        for(size_t i=0;i<h;++i){
            b[i]=finite(b[i]-step*db[i]);v[i]=finite(v[i]-step*dv[i]);
            for(size_t k=0;k<d;++k)w[i][k]=finite(w[i][k]-step*dw[i][k]);
        }
    }
    Vec probs;size_t correct=0;
    for(size_t r=0;r<x.size();++r){double p=forward(x[r]).second;probs.push_back(p);if((p>=.5)==(y[r]==1))++correct;}
    j::array weights;for(const auto& row:w)weights.emplace_back(json_vec(row));
    j::object model{{"w",std::move(weights)},{"b",json_vec(b)},{"v",json_vec(v)},{"bias",bias}};
    return {{"model",std::move(model)},{"initial_loss",initial},{"loss",loss()},{"training_accuracy",static_cast<double>(correct)/x.size()},{"predictions",json_vec(probs)},{"epochs",epochs}};
}
inline V predict_mlp(const j::object& req){
    auto m=req.at("model").as_object();auto w=matrix(m.at("w"));auto b=vector(m.at("b")),v=vector(m.at("v"));
    auto x=matrix(req.at("x"));double bias=bounded_number(m.at("bias"),-1e12,1e12);
    if(w.size()!=b.size()||b.size()!=v.size()||x[0].size()!=w[0].size())fail("modelo incompativel");
    Vec probs;for(const auto& row:x){Vec a;for(size_t i=0;i<w.size();++i)a.push_back(sigmoid(dot(w[i],row)+b[i]));probs.push_back(sigmoid(dot(v,a)+bias));}
    return json_vec(probs);
}
}
